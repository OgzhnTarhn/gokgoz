"""ADR 7: saha isleyicisini gercek yorungelerden cizilmis 4K video DOSYASIYLA uctan uca sinar.

Gokyuzu, ucak lekesi ve gurultu yapaydir. Ornek:
    uv run python tools/saha_video.py uret
    uv run python tools/saha_video.py olc
"""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from kalibrasyon_olcum import GUNLER, YER, G, Y, kur, ucuslar

from gokgoz.calibrate import MAX_GAP
from gokgoz.camera import focal_from_hfov, in_image, project
from gokgoz.field import detect_frames, load_detector, process
from gokgoz.geo import apparent_direction, enu_to_azel
from gokgoz.simulate import SimConfig, pointing_error, report
from gokgoz.videoread import sample_video

YERI, PARCA = Path("data/saha_sentetik"), 1200


def gorunenler(f, p, zaman, r):
    """Kameranin gordugu ornekler: saniye, ucus sirasi, piksel, boyut, yon, kontrast."""
    parca = []
    for i, tr in enumerate(f):
        if tr.t[-1] < zaman[0] or tr.t[0] > zaman[-1]:
            continue
        parlak = 1 if r.random() < 0.4 else -1
        s = np.flatnonzero((zaman >= tr.t[0]) & (zaman <= tr.t[-1]))
        pos, _, _, ok = tr.at(zaman[s], MAX_GAP)
        pos = np.where(ok[:, None], pos, [0.0, 0.0, -1.0])
        _, el, uzak = enu_to_azel(pos)
        px, on = project(p, apparent_direction(pos, YER.h))
        boy = p[3] * tr.wingspan_m / uzak
        on &= ok & in_image(px, G, Y, 5) & (el >= np.radians(8)) & (boy >= 2.5)
        if on.sum() < 2:
            continue
        hiz = np.gradient(px[on], axis=0)
        n = int(on.sum())
        parca.append(np.column_stack([
            s[on], np.full(n, i), px[on], boy[on], np.arctan2(hiz[:, 1], hiz[:, 0]),
            parlak * 45 * np.exp(-uzak[on] / 40e3),
        ]))  # fmt: skip
    return np.concatenate(parca)


def kuslar(sure, r):
    """Saatte uc kisa, rastgele iz; ucus sirasi -1."""
    parca = []
    for _ in range(max(1, round(3 * sure / 3600))):
        n = int(r.integers(5, 21))
        yon = r.uniform(0, 2 * np.pi) + np.cumsum(r.normal(0, 0.2, n))
        px = r.uniform([400, 300], [G - 400, Y - 300]) + np.cumsum(
            np.column_stack([np.cos(yon), np.sin(yon)]) * r.uniform(20, 60), axis=0
        )
        parca.append(np.column_stack([
            r.integers(0, sure - 25) + np.arange(n), np.full(n, -1), px, np.full(n, 6.0), yon,
            np.full(n, -30.0),
        ]))  # fmt: skip
    return np.concatenate(parca)


def leke(im, x, y, boy, yon, kontrast):
    """Hareket yonunde uzun, alt piksel konumlu Gauss lekesi ekler."""
    a, b = max(boy / 5, 0.7), max(boy / 12, 0.7)
    h = int(3 * a) + 2
    x0, y0 = max(int(x) - h, 0), max(int(y) - h, 0)
    x1, y1 = min(int(x) + h + 1, G), min(int(y) + h + 1, Y)
    u, v = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
    c, s = np.cos(yon), np.sin(yon)
    g = np.exp(-0.5 * (((u * c + v * s) / a) ** 2 + ((v * c - u * s) / b) ** 2))
    im[y0:y1, x0:x1] += (kontrast * g).astype(np.int16)


def uret_bir(arg):
    deneme, saat = arg
    cv2.setNumThreads(2)
    yer = YERI / str(deneme)
    if (yer / "gercek.json").exists():
        return f"{deneme}: var"
    yer.mkdir(parents=True, exist_ok=True)
    r = np.random.default_rng([700, deneme])
    gun = GUNLER[deneme % 2]
    f, gece = ucuslar(gun)
    p, tau, on = kur(r, 0)
    sure, t0 = int(saat * 3600), gece + r.uniform(8, 18 - saat) * 3600
    ornek = gorunenler(f, p, t0 + tau + np.arange(sure), r)
    cizilen = np.concatenate([ornek, kuslar(sure, r)])
    sirali = cizilen[np.argsort(cizilen[:, 0], kind="stable")]
    bas = np.searchsorted(sirali[:, 0], np.arange(sure + 1))

    bulut = cv2.GaussianBlur(r.normal(0, 1, (270, 1440)).astype(np.float32), (0, 0), 35)
    bulut *= 25 / np.abs(bulut).max()
    egim = np.linspace(120, 200, 270, dtype=np.float32)[:, None]
    gurultu = [np.round(r.normal(0, 2, (Y, G))).astype(np.int16) for _ in range(4)]
    w = None
    for s in range(sure):
        if s % PARCA == 0:  # telefonlar da uzun kaydi dosyalara boler
            if w is not None:
                w.release()
            w = cv2.VideoWriter(str(yer / f"video{s // PARCA}.avi"), cv2.CAP_OPENCV_MJPEG,
                                cv2.VideoWriter_fourcc(*"MJPG"), 1.0, (G, Y))  # fmt: skip
            w.set(cv2.VIDEOWRITER_PROP_QUALITY, 80)
        k = 0.1 * s  # bulut 0,8 px/sn kayar
        m = np.float32([[1, 0, -k], [0, 1, 0]])
        im = cv2.resize(cv2.warpAffine(bulut, m, (480, 270)) + egim, (G, Y)).astype(np.int16)
        for _, _, x, y, boy, yon, kon in sirali[bas[s] : bas[s + 1]]:
            leke(im, x, y, boy, yon, kon)
        im += np.roll(gurultu[s % 4], (int(r.integers(Y)), int(r.integers(G))), (0, 1))
        gri = np.clip(im, 0, 255).astype(np.uint8)
        w.write(cv2.cvtColor(gri, cv2.COLOR_GRAY2BGR))
        if s % 600 == 0:
            print(deneme, s, flush=True)
    w.release()
    np.savez(yer / "gercek_iz.npz", ornek=ornek, icao=np.array([x.icao for x in f]))
    hfov = 2 * np.arctan(G / 2 / on.mean[3])
    bilgi = {"p": p.tolist(), "tau": tau, "t0": t0, "gun": str(gun), "saat": saat,
             "yon": on.mean[0], "egim": on.mean[1], "hfov": hfov}  # fmt: skip
    assert abs(focal_from_hfov(G, hfov) - on.mean[3]) < 1e-6
    (yer / "gercek.json").write_text(json.dumps(bilgi), encoding="utf-8")
    return f"{deneme}: {sum(x.stat().st_size for x in yer.glob('*.avi')) / 1e6:.0f} MB, {len(ornek)} ornek"


def dogru_mu(iz, icao, ornek, adlar, t0):
    """Iz orneklerinin en az yarisi o ucusun gercek yerine 15 px'ten yakin mi?"""
    o = ornek[adlar[ornek[:, 1].astype(int)] == icao]
    yer = {int(a[0]): a[2:4] for a in o}
    s = np.round(np.asarray(iz.t) - t0).astype(int)
    yakin = [k in yer and np.hypot(*(yer[k] - q)) < 15 for k, q in zip(s, iz.px, strict=True)]
    return np.mean(yakin) >= 0.5


def bulma(det, ornek):
    """Boyutu en az 4 px olan gercek orneklerin 8 px icinde tespit edilme orani."""
    d, bulunan = {round(t): x for t, x in det}, []
    for a in ornek[ornek[:, 4] >= 4]:
        q = d.get(int(a[0]), np.zeros((0, 3)))
        bulunan.append(len(q) > 0 and np.hypot(*(q[:, :2] - a[2:4]).T).min() < 8)
    return float(np.mean(bulunan))


def olc_bir(yer):
    tespit = load_detector("runs/etiket/temiz_w8_s0/model.pt")
    b, z = json.loads((yer / "gercek.json").read_text()), np.load(yer / "gercek_iz.npz")
    p, bas = np.array(b["p"]), time.perf_counter()
    det = detect_frames(sample_video(sorted(yer.glob("video*.avi")), 1.0), tespit)
    f, _ = ucuslar(Path(b["gun"]))
    r = np.random.default_rng([701, int(yer.name)])
    bildirilen = [report(x, SimConfig(), r) for x in f]
    s = process(det, b["t0"], G, Y, b["yon"], b["egim"], b["hfov"], bildirilen, YER.h)
    c, izler = s.calibration, {t.id: t for t in s.tracks}
    d = {"deneme": int(yer.name), "guvenilir": s.trusted, "iz": len(izler),
         "gercek_ucak": len(np.unique(z["ornek"][:, 1])),
         "tespit_orani": round(bulma(det, z["ornek"]), 4),
         "ayrilan_ucak": s.held_out}  # fmt: skip
    if c is not None:
        e = pointing_error(c.p, p, G, Y) * 1e3
        es = [dogru_mu(izler[a], u, z["ornek"], z["icao"], b["t0"]) for a, u in c.used]
        d |= {"ucak": len(c.used), "yanlis_eslesme": int(len(es) - sum(es)),
              "medyan_mrad": round(float(np.median(e)), 3),
              "p90_mrad": round(float(np.percentile(e, 90)), 3),
              "saat_hatasi_s": round(float(c.tau - b["tau"]), 3)}  # fmt: skip
    return d | {"sure_sn": round(time.perf_counter() - bas, 1)}


def olc(cikti):
    satir = []
    with ProcessPoolExecutor(2) as h:
        for d in h.map(olc_bir, sorted(x.parent for x in YERI.glob("*/gercek.json"))):
            print(d, flush=True)
            satir.append(d)
    g = [x for x in satir if x["guvenilir"]]
    # ADR 11: cozulemeyen ucak da paydada kalir.
    a = [x["ayrilan_ucak"] for x in satir if x["ayrilan_ucak"]]
    ic, n = sum(x["bolge_icinde"] for x in a), sum(x["ucak"] + x["cozulemeyen"] for x in a)
    sonuc = {
        "denemeler": satir,
        "F-a": len(satir) >= 4 and len(g) >= 3 and all(x["medyan_mrad"] <= 2.5 for x in g),
        "F-b": len(g) > 0 and all(x["yanlis_eslesme"] == 0 for x in g),
        "V-a": n > 0 and ic >= 0.8 * n,
        "ayrilan_toplam": [ic, n],
    }
    cikti.write_text(json.dumps(sonuc, indent=2) + "\n", encoding="utf-8", newline="\n")
    print({k: sonuc[k] for k in ("F-a", "F-b", "V-a")})


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("komut", choices=["uret", "olc"])
    a.add_argument("--deneme", type=int, nargs="+", default=[0, 1, 2, 3])
    a.add_argument("--saat", type=float, default=1.0)
    a.add_argument("--cikti", type=Path, default=Path("docs/sonuclar/saha_sentetik.json"))
    a = a.parse_args()
    if a.komut == "olc":
        return olc(a.cikti)
    with ProcessPoolExecutor(4) as h:
        for x in h.map(uret_bir, [(d, a.saat) for d in a.deneme]):
            print(x, flush=True)


if __name__ == "__main__":
    main()
