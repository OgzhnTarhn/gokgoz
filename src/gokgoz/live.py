"""Canli izleme: en yeni kare, tespit, takip, kimlik, saglik ve yalniz bu bilgisayara acik ekran."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

from gokgoz.calibrate import Track, associate
from gokgoz.camera import project
from gokgoz.geo import azel_to_unit
from gokgoz.health import HealthMonitor, flight_offset
from gokgoz.session import LATENCY_S, Engine, header
from gokgoz.traffic import LiveTraffic

MAX_HOURS = 5.5  # gunluk 500 istek 45 sn'den sik kalsin
KEEP_S = 1800.0
SIGMA_TAU = 0.5  # canli karede bilinmeyen kamera gecikmesi
MIN_CHECK_SAMPLES = 20
SAMPLE_GATE_PX = 10.0


def is_camera(uri: str) -> bool:
    """Kamera kendi hizinda okunur; dosya ise elle yavaslatilir."""
    return str(uri).isdigit() or "://" in str(uri)


class LatestFrame:
    """Kaynagi ayri is parcaciginda okur, yalniz en yeni kareyi tutar; eski kareler atlanir."""

    def __init__(self, source, paced=False, wall=time.time):
        self.source, self.paced, self.wall = source, paced, wall
        self._item, self._stop = None, threading.Event()
        self._thread = threading.Thread(target=self._read, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_):
        self._stop.set()
        self._thread.join(timeout=5)
        if not self._thread.is_alive():
            self.source.close()

    def _read(self):
        while not self._stop.is_set():
            gray = self.source.read()
            if gray is None:
                self._stop.wait(0.2)
                continue
            self._item = (self.wall(), gray)
            if self.paced:
                self._stop.wait(1.0 / self.source.fps)

    def take(self):
        """Son alinandan beri gelen en yeni (zaman, kare); yoksa None."""
        item, self._item = self._item, None
        return item


class LivePipeline:
    """Kareleri unix zamaniyla isler ve son KEEP_S saniyeyi ekran biciminde tutar."""

    def __init__(self, cal, info, detect, site, step=1.0, scene=None):
        # Kayittaki saat farki elle yazilan baslangictan gelir; canlida gecerli degildir.
        cov = np.array(cal.cov, dtype=float)
        cov[8, :] = cov[:, 8] = 0.0
        cov[8, 8] = SIGMA_TAU**2
        self.cal = replace(cal, tau=0.0, cov=cov)
        self.info, self.detect, self.site, self.scene = info, detect, site, scene
        self.step_s = step
        self.traffic = LiveTraffic(site)
        self.engine = Engine(self.cal, step, self.traffic.identifier(sigma_latency=SIGMA_TAU))
        self.monitor = HealthMonitor(self.cal)
        self.frames, self.events = [], []
        self.start: float | None = None
        self.delay_s = 0.0
        self._samples: dict = {}
        self._head = header(self.cal, info["width"], info["height"], "", step, info["hours"])

    def _health(self, now):
        if self.scene is not None and self.scene.moved_at is not None:
            shift = np.degrees(self.scene.shift_px / self.cal.p[3])
            return ["shifted", round(float(shift), 3), 0]
        s = self.monitor.state
        shift = round(float(np.degrees(s.shift_rad)), 3)
        return [self.monitor.status_at(now), shift, s.n_flights]

    def _check_finished(self, t, det):
        """Izlerin ham noktalarini toplar; biten izi ucusuyla karsilastirip sagliga verir."""
        for trk in self.engine.tracks:
            samples = self._samples.setdefault(trk.id, [])
            if trk.last_t != t - self.start or not len(det):
                continue
            px, ok = project(self.cal.p, azel_to_unit(trk.x[0], trk.x[1])[None])
            dist = np.linalg.norm(det[:, :2] - px[0], axis=1) if ok[0] else np.array([np.inf])
            if dist.min() <= SAMPLE_GATE_PX:
                samples.append((t, *det[int(np.argmin(dist)), :2]))
                del samples[:-3600]
        alive = {trk.id for trk in self.engine.tracks}
        for key in [k for k in self._samples if k not in alive]:
            samples = np.array(self._samples.pop(key))
            if len(samples) < MIN_CHECK_SAMPLES:
                continue
            track = Track(str(key), samples[:, 0], samples[:, 1:], 1.0)
            pairs = associate([track], self.traffic.trajectories(), self.cal.p, 0.0,
                              np.radians(3.0), self.site.h)  # fmt: skip
            off = flight_offset(*pairs[0], self.cal, site_h=self.site.h) if pairs else None
            if off is not None:
                self.monitor.update(off)

    def process(self, t, gray):
        """Tek kareyi isler. t: karenin cekildigi unix zamani."""
        if gray.shape != (self.info["height"], self.info["width"]):
            raise ValueError(
                f"kamera {gray.shape[1]}x{gray.shape[0]} veriyor, kalibrasyon "
                f"{self.info['width']}x{self.info['height']} icin"
            )
        if self.start is None:
            self.start = t
        if self.scene is not None:
            self.scene.look(t, gray)
        det = np.asarray(self.detect(gray), dtype=float).reshape(-1, 3)
        got = self.traffic.received_t
        fresh = got is not None and t - got <= self.traffic.max_age_s
        frame, events = self.engine.step(
            t - self.start, det, self.traffic.at(t + LATENCY_S) if fresh else [],
            None if got is None else got - self.start, fresh, self._health(t),
        )  # fmt: skip
        self._check_finished(t, det)
        self.frames.append(frame)
        self.events += events
        oldest = frame["t"] - KEEP_S
        drop = next(i for i, f in enumerate(self.frames) if f["t"] >= oldest)
        del self.frames[:drop]
        self.events = [e for e in self.events if e["t"] >= oldest]

    def payload(self) -> bytes:
        """Ekranin okudugu JSON. Zamanlar tutulan ilk kareye goredir; taban o karenin yeridir."""
        base = self.frames[0]["t"]

        def shifted(rows):
            return [r | {"t": round(r["t"] - base, 2)} for r in rows]

        length = self.frames[-1]["t"] - base
        data = self._head | {
            "baslangic": datetime.fromtimestamp(self.start + base).strftime("%H:%M:%S"),
            "sure": round(max(length, self.step_s), 2),
            "kare": shifted(self.frames), "olay": shifted(self.events),
            "canli": {
                "oturum": int(self.start),
                "taban": base, "son_kare": round(self.start + self.frames[-1]["t"], 2),
                "gecikme": round(self.delay_s, 2),
            },
        }  # fmt: skip
        return json.dumps(data, separators=(",", ":"), allow_nan=False).encode()


class _Handler(SimpleHTTPRequestHandler):
    """Arayuz dosyalari ve canli oturum. Yon ve saat konumu ele verebilir; disariya acilmaz."""

    def send_head(self):
        # Baska bir sitenin alan adini 127.0.0.1'e cevirip veriyi okumasi engellenir.
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        if host not in ("127.0.0.1", "localhost"):
            self.send_error(403)
            return None
        return super().send_head()

    def do_GET(self):
        if self.path.split("?")[0] != "/oturum.json":
            super().do_GET()
            return
        if self.headers.get("Host", "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
            self.send_error(403)
            return
        body = self.server.payload
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def serve(folder, port, payload: bytes) -> ThreadingHTTPServer:
    """Yalniz 127.0.0.1'i dinler; server.payload degistikce ekran yenilenir."""
    server = ThreadingHTTPServer(("127.0.0.1", port), partial(_Handler, directory=str(folder)))
    server.daemon_threads = True
    server.payload = payload
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def run(source, pipe, ask, seconds, step, folder, port, lag_s=0.0, paced=False, wall=time.time):
    """Sure dolana ya da Ctrl+C'ye kadar izler. ask: (olay, veri) ya da None donduren yoklama."""
    end, due, server, pending = wall() + seconds, 0.0, None, None
    quiet_until = wall() + 10.0
    pool = ThreadPoolExecutor(1)
    try:
        with LatestFrame(source, paced, wall) as latest:
            while wall() < end:
                # Yavas ucus verisi yaniti kareleri bekletmesin.
                pending = pending or pool.submit(ask)
                if pending.done():
                    event, pending = pending.result(), None
                    if event and event[0] == "adsb":
                        pipe.traffic.add(event[1]["aircraft"], wall())
                item = latest.take() if wall() >= due else None
                if item is None:
                    if wall() >= quiet_until:
                        print("Kameradan goruntu gelmiyor; baglanti yeniden deneniyor.")
                        quiet_until = wall() + 60.0
                    time.sleep(0.02)
                    continue
                due = wall() + step
                quiet_until = wall() + 10.0
                pipe.process(item[0] - lag_s, item[1])
                pipe.delay_s = wall() - item[0]
                body = pipe.payload()
                if server is None:
                    server = serve(folder, port, body)
                    print(f"Ekran: http://127.0.0.1:{server.server_port}  (durdurmak: Ctrl+C)")
                server.payload = body
    except KeyboardInterrupt:
        pass
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        pool.shutdown(wait=False, cancel_futures=True)
