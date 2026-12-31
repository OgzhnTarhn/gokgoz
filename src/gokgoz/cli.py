"""Komut satiri: oturum kaydi, ozet, saha videosu isleme ve canli izleme."""

import argparse
import hashlib
import json
import os
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import datetime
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


def site_from_env(parser):
    """Konum yalniz ortam degiskeninden okunur; hicbir ciktiya yazilmaz."""
    try:
        lat, lon = float(os.environ["GOKGOZ_LAT"]), float(os.environ["GOKGOZ_LON"])
    except KeyError as exc:
        parser.error(f"{exc.args[0]} ortam degiskeni gerekli")
    return lat, lon, float(os.environ.get("GOKGOZ_ALT", 900.0))


def start_time(text):
    """Saat dilimli ISO zamani."""
    t = datetime.fromisoformat(text)
    if t.tzinfo is None:
        raise argparse.ArgumentTypeError("saat dilimi gerekli, or. 2026-12-30T10:00:05+03:00")
    return t


def read_mask(path, info, parser):
    """Videoyla ayni boyda siyah beyaz maske; beyaz = True."""
    import cv2

    # imdecode: OpenCV Windows'ta Turkce harfli yolu dogrudan acamaz.
    img = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None or img.shape != (info["height"], info["width"]):
        parser.error(f"{path.name} okunamadi ya da boyutu videoyla ayni degil")
    return img > 127


def process_video(a, where, parser):
    """Video dosyalarindan guven kararina kadar butun hat."""
    from gokgoz import field, session, simulate
    from gokgoz.calibrate import save_calibration
    from gokgoz.geo import Site
    from gokgoz.videoread import sample_video, video_info

    info = video_info(a.video[0])
    mask = read_mask(a.maske, info, parser) if a.maske else None
    frames, scene = sample_video(a.video, a.adim), None
    if a.manzara:
        scene = field.SceneWatch(read_mask(a.manzara, info, parser))
        frames = scene.watch(frames)
    det = field.detect_frames(frames, field.load_detector(a.agirlik), mask, a.puan)
    flights, start = simulate.load_flights(a.ucus, Site(*where)), a.baslangic.timestamp()
    result = field.process(
        det, start, info["width"], info["height"], *np.radians([a.yon, a.egim, a.hfov]),
        flights, where[2], moved_at=scene.moved_at if scene else None, linker=a.izleyici,
    )  # fmt: skip
    a.cikti.mkdir(parents=True, exist_ok=True)
    note = scene.note() if scene else "denetlenmedi: --manzara verilmedi"
    report = result.report() | {"sabitlik": note, "izleyici": a.izleyici}
    text = json.dumps(report, indent=2, ensure_ascii=False)
    (a.cikti / "rapor.json").write_text(text + "\n", encoding="utf-8")
    np.savez_compressed(
        a.cikti / "tespit.npz",
        t=np.array([t for t, _ in det]),
        sayi=np.array([len(d) for _, d in det]),
        det=np.concatenate([d for _, d in det]) if det else np.zeros((0, 3)),
    )
    print(text)
    screen, saved = a.cikti / "oturum.json", a.cikti / "kalibrasyon.json"
    if not result.trusted:
        for old in (screen, saved):  # eski kosunun ciktisi yeni sonucmus gibi durmasin
            old.unlink(missing_ok=True)
        return
    if result.used_until is None:
        hours = det[-1][0] / 3600
        save_calibration(result.calibration, saved, info["width"], info["height"], hours)
    else:
        saved.unlink(missing_ok=True)  # kamera oynadi; bu yon artik gecerli degil
    data = session.build_session(
        det, start, a.baslangic.strftime("%H:%M:%S"), info["width"], info["height"],
        result.calibration, flights, a.adim, result.used_until, scene.shift_px if scene else 0.0,
    )  # fmt: skip
    screen.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"Ekranda gormek icin arayuzde 'Oturum dosyası aç' ile secin: {screen}")


def watch_live(a, where, parser):
    """Guvenilir kalibrasyonla kamerayi canli izler; ekran yalniz bu bilgisayara acilir."""
    from gokgoz import field, live
    from gokgoz.calibrate import load_calibration, trustworthy
    from gokgoz.geo import Site

    if not 0 < a.sure <= live.MAX_HOURS:
        parser.error(f"--sure 0 ile {live.MAX_HOURS} saat arasinda olmali (gunluk istek hakki)")
    if not (a.arayuz / "index.html").exists():
        parser.error(f"ekran bulunamadi: {a.arayuz}; ui klasorunde 'npm run build' calistirin")
    try:
        cal, info = load_calibration(a.kalibrasyon)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(f"kalibrasyon okunamadi ({type(exc).__name__}); once 'gokgoz isle' calistirin")
    if not trustworthy(cal):
        parser.error("kalibrasyon guvenilir degil; daha uzun kayitla yeniden 'gokgoz isle'")
    mask = read_mask(a.maske, info, parser) if a.maske else None
    scene = field.SceneWatch(read_mask(a.manzara, info, parser)) if a.manzara else None
    net = field.load_detector(a.agirlik)

    def detect(gray):
        return field.detect_frames([(0.0, gray)], net, mask, a.puan)[0][1]

    pipe = live.LivePipeline(cal, info, detect, Site(*where), a.adim, scene)
    interval = poll_interval(a.sure * 3600)
    poller = AdsbPoller(adsb_fetcher(where[0], where[1]), min_interval=interval)
    live.run(make_source(a.kaynak, a.fps), pipe, lambda: ask(poller), a.sure * 3600, a.adim,
             a.arayuz, a.port, a.gecikme, paced=not live.is_camera(a.kaynak))  # fmt: skip
    a.cikti.mkdir(parents=True, exist_ok=True)
    if pipe.frames:
        (a.cikti / "oturum.json").write_bytes(pipe.payload())
        print(f"Son bolum kaydedildi: {a.cikti / 'oturum.json'}")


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
    i = sub.add_parser("isle", help="saha videosu: tespit, iz, kalibrasyon, guven karari")
    i.add_argument("video", type=Path, nargs="+", help="arka arkaya cekilmis dosyalar, sirayla")
    i.add_argument("--baslangic", type=start_time, required=True, help="ISO zaman, dilimiyle")
    i.add_argument("--yon", type=float, required=True, help="pusula yonu, derece (+-10 yeter)")
    i.add_argument("--egim", type=float, required=True, help="ufkun ustune bakis, derece")
    i.add_argument("--hfov", type=float, default=65.0, help="yatay gorus acisi, derece")
    i.add_argument("--ucus", type=Path, required=True, help="tools/trafik_indir.py ciktisi")
    i.add_argument("--adim", type=float, default=1.0, help="kare araligi, saniye")
    i.add_argument("--puan", type=float, default=0.3, help="en dusuk tespit puani")
    i.add_argument("--maske", type=Path, help="beyaz = kullanilacak gokyuzu")
    i.add_argument("--manzara", type=Path, help="beyaz = duragan ufuk/cati; oynamayi denetler")
    i.add_argument("--izleyici", choices=["ardisik", "seyrek"], default="ardisik",
                   help="seyrek: kucuk ucaklar icin, denemelik (ADR 12)")  # fmt: skip
    i.add_argument("--agirlik", type=Path, default=Path("runs/etiket/temiz_w8_s0/model.pt"))
    i.add_argument("--cikti", type=Path, default=Path("data/saha/sonuc"))
    c = sub.add_parser("canli", help="kalibre edilmis kamerayi canli izle")
    c.add_argument("--kaynak", required=True, help="aygit no | rtsp://... | dosya (deneme)")
    c.add_argument("--kalibrasyon", type=Path, default=Path("data/saha/sonuc/kalibrasyon.json"))
    c.add_argument("--sure", type=float, default=2.0, help="saat")
    c.add_argument("--adim", type=float, default=1.0, help="kare araligi, saniye")
    c.add_argument("--fps", type=float, default=30.0, help="yalniz dosya kaynaginda okuma hizi")
    c.add_argument("--gecikme", type=float, default=0.0, help="kameranin bilinen gecikmesi, sn")
    c.add_argument("--puan", type=float, default=0.3, help="en dusuk tespit puani")
    c.add_argument("--maske", type=Path, help="beyaz = kullanilacak gokyuzu")
    c.add_argument("--manzara", type=Path, help="beyaz = duragan ufuk/cati; oynamayi denetler")
    c.add_argument("--agirlik", type=Path, default=Path("runs/etiket/temiz_w8_s0/model.pt"))
    c.add_argument("--arayuz", type=Path, default=Path("ui/out"))
    c.add_argument("--port", type=int, default=8090)
    c.add_argument("--cikti", type=Path, default=Path("data/canli"))
    a = p.parse_args(argv)
    if a.cmd == "ozet":
        print(json.dumps(summary(a.dizin), indent=2))
        return
    if a.cmd == "canli":
        watch_live(a, site_from_env(p), p)
        return
    if a.cmd == "isle":
        process_video(a, site_from_env(p), p)
        return
    poller = None
    if a.adsb:
        lat, lon, _ = site_from_env(p)
        poller = AdsbPoller(adsb_fetcher(lat, lon), min_interval=poll_interval(a.sure))
    record(make_source(a.kaynak, a.fps), poller, a.cikti, a.sure, a.kareleri_yaz)
    print(json.dumps(summary(a.cikti), indent=2))


if __name__ == "__main__":
    main()
