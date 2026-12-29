"""Komut satiri: oturum kaydi, ozet ve birebir oynatma denetimi."""

import argparse
import hashlib
import json
import os
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

import numpy as np

from gokgoz.record import AdsbPoller, Recorder, Replay, normalize_adsblol

AGENT = "gokgoz/0.1 (kisisel arastirma)"


class SyntheticSource:
    """Kamera olmadan uzun sureli kayit denemesi icin hareketli noktali gokyuzu."""

    def __init__(self, width=640, height=360, fps=2.0):
        self.shape, self.fps, self.n = (height, width), fps, 0

    def read(self):
        h, w = self.shape
        img = np.full((h, w), 170, np.uint8)
        x, y = (self.n * 3) % (w - 4), h // 2 + int(40 * np.sin(self.n / 50))
        img[y : y + 3, x : x + 3] = 90
        self.n += 1
        return img

    def close(self):
        pass


class VideoSource:
    """OpenCV kaynagi (dosya, aygit numarasi ya da RTSP); kopunca yeniden baglanir."""

    def __init__(self, uri, fps, retry_s=5.0):
        self.uri, self.fps, self.retry_s = int(uri) if str(uri).isdigit() else uri, fps, retry_s
        self.cap, self.next_try = None, 0.0

    def read(self):
        import cv2

        if self.cap is None:
            if time.monotonic() < self.next_try:
                return None
            self.cap = cv2.VideoCapture(self.uri)
        ok, img = self.cap.read()
        if not ok:
            self.close()
            self.next_try = time.monotonic() + self.retry_s
            return None
        return img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None


def adsb_fetcher(lat, lon, radius_nm=80):
    """adsb.lol nokta sorgusu. Konum yalniz istek adresinde kullanilir, kayda yazilmaz."""
    url = f"https://api.adsb.lol/v2/point/{lat:.2f}/{lon:.2f}/{radius_nm}"

    def fetch():
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.load(r)
        except OSError as exc:
            # Hata metni adresi (dolayisiyla konumu) tasiyabilir; yalniz tur ve kod yazilir.
            raise RuntimeError(f"{type(exc).__name__} {getattr(exc, 'code', '')}".strip()) from None

    return fetch


def make_source(uri, fps):
    return SyntheticSource(fps=fps) if uri == "sentetik" else VideoSource(uri, fps)


def ask(poller):
    """ADS-B yoklamasi: (olay turu, veri) ya da sirasi gelmediyse None."""
    reply = poller.poll()
    if reply is None:
        return None
    if "error" in reply:
        return "adsb_error", {"error": reply["error"]}
    return "adsb", {"aircraft": normalize_adsblol(reply, time.time())}


def record(source, poller, out, seconds, save_frames=False, clock=time.monotonic, sleep=time.sleep):
    """Kaynak ya da ADS-B kopsa da surer; her olay (kopma dahil) kayda gecer."""
    out, start, connected, tick = Path(out), clock(), None, 0
    config = {"source": type(source).__name__, "fps": source.fps, "adsb": poller is not None}
    # Yavas ADS-B yaniti kareleri bekletmesin diye istek ayri is parcaciginda yapilir.
    pending = None
    with ThreadPoolExecutor(1) as pool, Recorder(out, config) as rec:
        while clock() - start < seconds:
            img = source.read()
            if (img is not None) != connected:
                connected = img is not None
                rec.write("source", {"connected": connected})
            if img is not None:
                row = {"n": tick, "shape": list(img.shape), "mean": round(float(img.mean()), 3)}
                row["sha"] = hashlib.sha256(img.tobytes()).hexdigest()[:16]
                if save_frames:
                    import cv2

                    row["file"] = f"kare-{tick:07d}.png"
                    ok, buf = cv2.imencode(".png", img)
                    (out / row["file"]).write_bytes(buf.tobytes())
                rec.write("frame", row)
            if poller is not None:
                pending = pending or pool.submit(ask, poller)
                if wait([pending], timeout=min(0.02, 0.1 / source.fps)).done:
                    if event := pending.result():
                        rec.write(*event)
                    pending = None
            tick += 1
            sleep(max(0.0, start + tick / source.fps - clock()))
    source.close()


def summary(directory):
    """Olay sayilari, en uzun kare boslugu ve icerik ozeti (birebirlik denetimi icin)."""
    rep, kinds, digest, frames = Replay(directory), Counter(), hashlib.sha256(), []
    first = last = None
    for e in rep:
        kinds[e.kind] += 1
        digest.update(json.dumps([e.kind, e.t, e.mono, e.data], sort_keys=True).encode())
        first, last = first if first is not None else e.mono, e.mono
        if e.kind == "frame":
            frames.append(e.mono)
    gap = float(np.max(np.diff(frames))) if len(frames) > 1 else None
    return {
        "events": dict(kinds),
        "bad_lines": rep.bad,
        "seconds": None if first is None else round(last - first, 1),
        "longest_frame_gap_s": None if gap is None else round(gap, 3),
        "digest": digest.hexdigest(),
    }


def poll_interval(duration_s, daily=500, reserve=50, shortest=15.0):
    """Gunluk istek hakkini kayda yayar. 45 sn ustu bosluk kalibrasyonda kullanilamaz (MAX_GAP)."""
    return max(shortest, duration_s / (daily - reserve))


def main(argv=None):
    p = argparse.ArgumentParser(prog="gokgoz", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("kaydet", help="kamera ve ADS-B oturumu kaydet")
    k.add_argument("cikti", type=Path)
    k.add_argument("--kaynak", default="sentetik", help="sentetik | dosya | aygit no | rtsp://...")
    k.add_argument("--fps", type=float, default=2.0)
    k.add_argument("--sure", type=float, default=3600.0, help="saniye")
    k.add_argument("--adsb", action="store_true", help="GOKGOZ_LAT / GOKGOZ_LON ortamindan")
    k.add_argument("--kareleri-yaz", action="store_true")
    o = sub.add_parser("ozet", help="kaydi oynat, say ve ozetini cikar")
    o.add_argument("dizin", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "ozet":
        print(json.dumps(summary(a.dizin), indent=2))
        return
    poller = None
    if a.adsb:
        try:
            lat, lon = float(os.environ["GOKGOZ_LAT"]), float(os.environ["GOKGOZ_LON"])
        except KeyError as exc:
            p.error(f"{exc.args[0]} ortam degiskeni gerekli")
        poller = AdsbPoller(adsb_fetcher(lat, lon), min_interval=poll_interval(a.sure))
    record(make_source(a.kaynak, a.fps), poller, a.cikti, a.sure, a.kareleri_yaz)
    print(json.dumps(summary(a.cikti), indent=2))


if __name__ == "__main__":
    main()
