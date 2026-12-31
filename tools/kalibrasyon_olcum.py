"""ADR 1 ve 2'deki kalibrasyon ve saglik olcutlerini gercek Ankara yorungeleriyle olcer.

Yorungeler gercek, kamera ve gurultu benzetimdir. Her deneme rastgele kamera, baslangic saati ve
gurultu kullanir; iki gunluk trafik ortak oldugundan denemeler trafik acisindan bagimsiz degildir.

Ornek: uv run python tools/kalibrasyon_olcum.py sure --deneme 60 --is 6
"""

import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np  # noqa: E402
from scipy.stats import beta, chi2  # noqa: E402

from gokgoz.calibrate import (  # noqa: E402
    Prior,
    associate,
    calibrate,
    direction_covariance,
    tangent_basis,
    trustworthy,
)
from gokgoz.camera import focal_from_hfov, unproject  # noqa: E402
from gokgoz.field import LINKERS  # noqa: E402
from gokgoz.geo import Site  # noqa: E402
from gokgoz.health import HealthMonitor, flight_offset  # noqa: E402
from gokgoz.motion import MotionHint  # noqa: E402
from gokgoz.simulate import (  # noqa: E402
    DetectorRates,
    SimConfig,
    load_flights,
    observe,
    observe_frames,
    pointing_error,
)
from gokgoz.tracker import Tracker  # noqa: E402

YER = Site(39.93, 32.86, 900.0)
G, Y = 3840, 2160
DER = np.pi / 180
GUNLER = [Path("data/adsb/2026-12-23.parquet"), Path("data/adsb/2026-12-20.parquet")]
# ADR 3: katsayi bu gun gorulmeden secildi; yalniz "dogrula" olcumunde kullanilir.
AYRI_GUN = Path("data/adsb/2026-12-21.parquet")
# ADR 10: dedektorun ayri test setindeki basarisi ve o karelerin alani.
DEDEKTOR, AOT_ALAN = Path("docs/sonuclar/etiket_test.json"), 2448 * 2048
ZINCIR = {  # (yon, saat, sahte)
    "ana": [(0, 3, 0.0), (0, 3, 0.1)],
    "yon": [(180, 3, 0.0), (225, 3, 0.0), (270, 3, 0.0)],
    "sure": [(0, 1, 0.0), (0, 6, 0.0), (0, 10, 0.0)],
}
_UCUS = {}


def ucuslar(gun):
    if gun not in _UCUS:
        f = load_flights(gun, YER)
        gece = np.floor(np.median([x.t[0] for x in f]) / 86400) * 86400 - 3 * 3600
        _UCUS[gun] = (f, gece)
    return _UCUS[gun]


def kur(r, yon):
    """Rastgele gercek kamera, saat farki ve kaba on bilgi."""
    f = focal_from_hfov(G, 65 * DER)
    p = np.array(
        [
            (yon + r.uniform(-5, 5)) * DER,
            r.uniform(26, 32) * DER,
            r.uniform(-2, 2) * DER,
            f * r.uniform(0.97, 1.03),
            G / 2 + r.normal(0, 8),
            Y / 2 + r.normal(0, 8),
            r.uniform(-0.1, 0.02),
            0.0,
        ]
    )
    on = Prior.rough(
        p[0] + r.normal(0, 7) * DER, p[1] + r.normal(0, 3) * DER, f * r.uniform(0.95, 1.05), G, Y
    )
    return p, r.uniform(-1, 1), on


def sapma(cal, p, px):
    a, b = unproject(cal.p, px), unproject(p, px)
    ce, el = tangent_basis(b)
    return np.column_stack([((a - b) * ce).sum(1), ((a - b) * el).sum(1)])


def dedektor_oranlari(kume, model="temiz_w8"):
    """Olculmus sonuc dosyasindan boyuta gore bulma orani; yanlis tespit alana gore buyur."""
    d = json.loads(DEDEKTOR.read_text(encoding="utf-8"))
    k = d["kosullar"][model]
    oran = tuple(k[f"recall_8px_boyut_{b}"] for b in ("0-8", "8-16", "16+"))
    return DetectorRates((8.0, 16.0), oran, d["fppi"] * G * Y / AOT_ALAN, kume)


def tek_kalibrasyon(arg, oranlar=None, izleyici="ardisik"):
    tohum, yon, saat, sahte, *ayri = arg
    r = np.random.default_rng([tohum, int(yon), int(saat * 10), int(sahte * 100)])
    f, gece = ucuslar(AYRI_GUN if ayri else GUNLER[tohum % 2])
    p, tau, on = kur(r, yon)
    t0 = gece + r.uniform(8, 18 - saat) * 3600
    if oranlar is None:
        o = observe(f, p, tau, t0, t0 + saat * 3600, YER, SimConfig(spoof_frac=sahte), r)
    else:
        cfg = SimConfig(spoof_frac=sahte, dt=1.0)
        o = observe_frames(f, p, tau, t0, t0 + saat * 3600, YER, cfg, oranlar, r, LINKERS[izleyici])
    c = calibrate(o.tracks, o.reported, on, site_h=YER.h)
    s = {"yon": yon, "saat": saat, "sahte": sahte, "iz": len(o.tracks), "bulundu": c is not None}
    if oranlar is not None:
        izli = {i for i in o.truth.values() if i}
        s["gecis"] = [[b, i in izli] for i, b, n in o.passes if n >= 8]
        s["sahte_iz"] = sum(v is None for v in o.truth.values())
    if c is None:
        return s
    e = pointing_error(c.p, p, G, Y) * 1e3
    px = np.array([[G / 2, Y / 2], [G * 0.15, Y * 0.2]])
    d, k = sapma(c, p, px), direction_covariance(c, px)
    m2 = [float(d[i] @ np.linalg.solve(k[i], d[i])) for i in range(2)]
    return s | {
        "medyan": float(np.median(e)),
        "p90": float(np.percentile(e, 90)),
        "ucak": len(c.used),
        "yanlis": sum(o.truth[a] != b for a, b in c.used),
        "yakinsadi": bool(c.converged),
        "guvenilir": trustworthy(c),
        "merkez_m2": m2[0],
        "kose_m2": m2[1],
        "bildirilen_mrad": float(np.sqrt(np.trace(k[0])) * 1e3),
    }


def tek_hareket(tohum):
    """ADR 13, H-a: gercek trafikte ucak izlerinin kacina keskin donus isareti konuyor?"""
    r = np.random.default_rng([80_000 + tohum])
    f, gece = ucuslar(GUNLER[tohum % 2])
    p, tau, _ = kur(r, r.uniform(0, 360))
    t0 = gece + r.uniform(8, 17) * 3600
    # Tespit kusursuz: olculen, izleyicinin degil hareket kuralinin yanilma payi.
    cfg = SimConfig(dt=1.0, p_detect_track=1.0, false_tracks_per_hour=0.0)
    o = observe(f, p, tau, t0, t0 + 3600, YER, cfg, r)
    izleyici, ipucu, son = Tracker(p), MotionHint(), {}
    bas = t0 - tau
    kare = [[] for _ in range(3600)]
    for iz in o.tracks:
        for t, px in zip(iz.t, iz.px, strict=True):
            kare[int(round(t - bas))].append(px)
    for t, k in enumerate(kare):
        son |= {a: b for a, b in ipucu.update(t, izleyici.step(t, k)).items() if b}
    return {"iz": len(son), "keskin": sum(v == "keskin" for v in son.values())}


def tek_zincir(arg):
    *kosul, kume, izleyici = arg
    return tek_kalibrasyon(tuple(kosul), dedektor_oranlari(kume), izleyici)


def zincir_ozeti(sonuc):
    """ADR 10: cozulemeyen deneme sonsuz hatali sayilir, oranlar butun denemeleredir."""
    tam = [s["medyan"] if s["bulundu"] and s["yakinsadi"] else np.inf for s in sonuc]
    sira = np.sort(tam)

    def yuzdelik(q):
        v = sira[min(len(sira) - 1, int(np.ceil(q * len(sira))) - 1)]
        return round(float(v), 3) if np.isfinite(v) else None

    guven = [s for s in sonuc if s.get("guvenilir")]
    gecis = [g for s in sonuc for g in s["gecis"]]
    ize = {}
    for ad, a, b in (("4-8", 4, 8), ("8-16", 8, 16), ("16+", 16, np.inf)):
        v = [bulundu for boy, bulundu in gecis if a <= boy < b]
        ize[ad] = [sum(v), len(v)]
    return ozetle(sonuc) | {
        "hepsi_medyan_mrad": yuzdelik(0.5),
        "hepsi_p90_mrad": yuzdelik(0.9),
        "guvenilir": len(guven),
        "guvenilir_yanlis": sum(s["medyan"] > 5.0 for s in guven),
        "ize_donusen_gecis": ize,
        "saatte_sahte_iz": round(sum(s["sahte_iz"] for s in sonuc) / sum(s["saat"] for s in sonuc), 2),
    }


def oran_araligi(k, n):
    a = beta.ppf(0.025, k, n - k + 1) if k else 0.0
    b = beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return [round(float(a), 4), round(float(b), 4)]


def ozetle(sonuc):
    n, iyi = len(sonuc), [s for s in sonuc if s["bulundu"] and s["yakinsadi"]]
    if not iyi:
        return {"deneme": n, "cozulen": 0}
    esik = chi2.ppf(0.95, 2)
    med = np.array([s["medyan"] for s in iyi])
    ozet = {
        "deneme": n,
        "cozulen": len(iyi),
        "sessiz_yanlis": sum(s["medyan"] > 5.0 for s in iyi),
        "ucak_medyan": float(np.median([s["ucak"] for s in iyi])),
        "medyan_mrad": round(float(np.median(med)), 3),
        "denemelerin_p90_mrad": round(float(np.percentile(med, 90)), 3),
        "goruntu_p90_mrad_medyani": round(float(np.median([s["p90"] for s in iyi])), 3),
        "bildirilen_mrad_medyani": round(float(np.median([s["bildirilen_mrad"] for s in iyi])), 3),
        "yanlis_eslesme": sum(s["yanlis"] for s in iyi),
        "toplam_eslesme": sum(s["ucak"] for s in iyi),
    }
    for ad in ("merkez_m2", "kose_m2"):
        k = sum(s[ad] < esik for s in iyi)
        ozet["kapsama_" + ad[:-3]] = [round(k / len(iyi), 3), oran_araligi(k, len(iyi))]
    return ozet


def tek_saglik(arg):
    """Kalibre et, sonra kaydir (ya da kaydirma) ve izleyiciyi sonraki trafikle calistir."""
    tohum, kayma, gun_sayisi = arg
    r = np.random.default_rng([7, tohum, int(kayma * 1000)])
    f, gece = ucuslar(GUNLER[tohum % 2])
    p, tau, on = kur(r, 0)
    cfg = SimConfig(spoof_frac=0.05)
    o = observe(f, p, tau, gece + 8 * 3600, gece + 12 * 3600, YER, cfg, r)
    cal = calibrate(o.tracks, o.reported, on, site_h=YER.h)
    if cal is None or not cal.converged:
        return None
    q = p.copy()
    if kayma:
        a = r.uniform(0, 2 * np.pi)
        q[0] += kayma * DER * np.cos(a) / np.cos(p[1])
        q[1] += kayma * DER * np.sin(a)
    izleyici, alarm, ucus_say = HealthMonitor(cal), 0, 0
    for g in range(gun_sayisi):
        # Alarm testinde baska gunun trafigi: kalibrasyonla ayni ucuslar tekrar kullanilmaz.
        f2, gece2 = ucuslar(GUNLER[(tohum + 1 + g) % 2])
        if kayma:
            izleyici.reset(cal)
        gun = observe(f2, q, tau, gece2 + 8 * 3600, gece2 + 18 * 3600, YER, cfg, r)
        cift = associate(gun.tracks, gun.reported, cal.p, cal.tau, 3 * DER, YER.h)
        cift.sort(key=lambda c: c[0].t[-1])
        ilk = None
        for iz, yor in cift:
            s = flight_offset(iz, yor, cal, site_h=YER.h)
            if s is None:
                continue
            ucus_say += 1
            ilk = ilk or iz.t[0]
            if izleyici.update(s).status == "shifted":
                if kayma:
                    return {"ucak": ucus_say, "dakika": (iz.t[-1] - ilk) / 60}
                alarm += 1
                izleyici.reset(cal)
    return {"alarm": alarm, "gun": gun_sayisi, "ucus": ucus_say, "ucak": None}


def main():
    a = argparse.ArgumentParser(description=__doc__)
    olcumler = ["sure", "kapsama", "dogrula", "yon", "guven", "saglik", "zincir", "hareket"]
    a.add_argument("olcum", choices=olcumler)
    a.add_argument("--bolum", choices=list(ZINCIR), default="ana", help="yalniz zincir icin")
    a.add_argument("--deneme", type=int, default=60)
    a.add_argument("--is", dest="is_", type=int, default=6)
    a.add_argument("--cikti", type=Path, default=Path("docs/sonuclar"))
    a.add_argument("--izleyici", choices=list(LINKERS), default="ardisik", help="zincir icin")
    a = a.parse_args()
    t0, n = time.time(), a.deneme
    cikti = {}
    with ProcessPoolExecutor(a.is_) as h:
        if a.olcum == "hareket":
            s = list(h.map(tek_hareket, range(n)))
            iz, keskin = sum(x["iz"] for x in s), sum(x["keskin"] for x in s)
            oran = [round(keskin / max(iz, 1), 4), oran_araligi(keskin, max(iz, 1))]
            cikti = {"saat": n, "ucak_izi": iz, "keskin": keskin, "oran": oran}
        elif a.olcum == "zincir":
            kosul = [(*k, kume) for k in ZINCIR[a.bolum] for kume in (0.0, 30.0)]
            is_ = [(70_000 + i, *k, a.izleyici) for k in kosul for i in range(n)]
            sonuc = list(h.map(tek_zincir, is_))
            for j, (yon, saat, sahte, kume) in enumerate(kosul):
                ad = f"yon{yon}_saat{saat}_sahte{sahte}_kume{kume:.0f}"
                cikti[ad] = zincir_ozeti(sonuc[j * n : (j + 1) * n])
        elif a.olcum == "saglik":
            for kayma in (0.05, 0.1, 0.2, 0.5, 1.0):
                s = [x for x in h.map(tek_saglik, [(i, kayma, 1) for i in range(n)]) if x]
                u = np.array([x["ucak"] or np.inf for x in s], float)
                dk = [x["dakika"] for x in s if x["ucak"]]
                cikti[f"kayma_{kayma}"] = {
                    "deneme": len(s),
                    "bir_gunde_bulunan": int(np.isfinite(u).sum()),
                    "ucak_medyan": float(np.median(u)) if np.isfinite(np.median(u)) else None,
                    "ucak_p90": float(np.sort(u)[int(0.9 * (len(u) - 1))])
                    if np.isfinite(np.sort(u)[int(0.9 * (len(u) - 1))])
                    else None,
                    "dakika_medyan": round(float(np.median(dk)), 1) if dk else None,
                }
            s = [x for x in h.map(tek_saglik, [(1000 + i, 0.0, 6) for i in range(n)]) if x]
            gun, al = sum(x["gun"] for x in s), sum(x["alarm"] for x in s)
            cikti["kaymasiz"] = {
                "gun": gun,
                "ucus": sum(x["ucus"] for x in s),
                "yanlis_alarm": al,
                "yedi_gunde": round(7 * al / gun, 3),
                "yedi_gunde_ust_sinir_95": round(7 * chi2.ppf(0.95, 2 * (al + 1)) / 2 / gun, 3),
            }
        else:
            kosul = {
                "sure": [(0, s, k) for k in (0.0, 0.1) for s in (0.5, 1, 2, 3, 6)],
                "kapsama": [(0, 3, 0.0)],
                "dogrula": [(0, 3, 0.0, True)],
                "guven": [(y, s, 0.0, True) for y in (0, 180, 225, 270) for s in (1, 3)],
                "yon": [(y, 3, 0.0) for y in range(0, 360, 45)],
            }[a.olcum]
            is_ = [(i, *k) for k in kosul for i in range(n)]
            if a.olcum == "dogrula":
                is_ = [(50_000 + i, *k[1:]) for i, *k in ((x[0], *x) for x in is_)]
            if a.olcum == "guven":
                is_ = [(60_000 + i, *k) for i, *k in is_]
            sonuc = list(h.map(tek_kalibrasyon, is_, chunksize=2))
            for j, k in enumerate(kosul):
                ad = f"yon{k[0]}_saat{k[1]}_sahte{k[2]}"
                cikti[ad] = ozetle(sonuc[j * n : (j + 1) * n])
                if a.olcum == "guven":
                    g = [s for s in sonuc[j * n : (j + 1) * n] if s.get("guvenilir")]
                    cikti[ad]["guvenilir"] = len(g)
                    cikti[ad]["guvenilir_yanlis"] = sum(s["medyan"] > 5.0 for s in g)
    a.cikti.mkdir(parents=True, exist_ok=True)
    ad = a.olcum
    if ad == "zincir":
        ad += f"_{a.bolum}" + ("_seyrek" if a.izleyici == "seyrek" else "")
    yol = a.cikti / f"kalibrasyon_{ad}.json"
    yol.write_text(json.dumps(cikti, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(cikti, indent=1, ensure_ascii=False), f"\n{time.time() - t0:.0f} sn")


if __name__ == "__main__":
    main()
