"""Svanstrom veri setinin gorunur (V) videolarini onbellek dosyalarina hazirlar.

data/svanstrom/onbellek/{egitim,dogrulama,test}.npy  uint8 (N, 512, 640)
data/svanstrom/onbellek/{...}.parquet                kutular; 'sira' sutunu dizideki kare numarasidir
"""

import argparse
import concurrent.futures as cf
import io
import re
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
import scipy.io as sio
from scipy.io.matlab._mio5 import MatFile5Reader

Y, G = 512, 640
SINIFLAR = ("AIRPLANE", "BIRD", "DRONE", "HELICOPTER")


def hucre(f):
    """MATLAB .mat dosyasindaki MCOS hucre dizisini okur."""
    w = sio.loadmat(f)["__function_workspace__"].tobytes()
    r = MatFile5Reader(io.BytesIO(b"\0" * 124 + w[:4] + w[8:]), struct_as_record=True)
    r.initialize_read()
    r.mat_stream.seek(128)
    h, _ = r.read_var_header()
    v = r.read_var_array(h, process=False)
    return v["MCOS"].ravel()[0]["_ObjectMetadata"].ravel()[0].ravel()


def kutular(mat_path):
    """Etiket dosyasindan sinif -> kare basina (n, 4) x, y, w, h dizileri dondurur.

    MATLAB koordinatlari 1 tabanlidir; x ve y'den 1 cikarilir.
    """
    c = hucre(mat_path)
    ld = next(
        x["LabelData"].ravel()[0]
        for x in c
        if "LabelData" in (getattr(getattr(x, "dtype", None), "names", None) or ())
    )
    sonuc = {}
    for sinif in SINIFLAR:
        alan = ld[sinif]
        if alan.size == 1 and isinstance(alan.ravel()[0], np.ndarray) and alan.ravel()[0].dtype == object:
            alan = alan.ravel()[0]
        kareler = []
        for e in alan.ravel():
            if getattr(e, "dtype", None) is not None and e.dtype.names:
                # Bazi dosyalarda kutu, Position alani olan bir yapinin icinde durur.
                dolu = [np.reshape(q, (-1, 4)) for q in e["Position"].ravel() if np.size(q)]
                e = np.concatenate(dolu) if dolu else np.zeros((0, 4))
            a = np.asarray(e, dtype=np.float64).reshape(-1, 4).copy()
            if len(a):
                a[:, 0] -= 1
                a[:, 1] -= 1
            kareler.append(a)
        sonuc[sinif] = kareler
    return sonuc


def youtube_klipleri(xlsx_path):
    """Telif durumu belirsiz youtube kliplerini (sinif, numara) kumesi olarak dondurur."""
    with zipfile.ZipFile(xlsx_path) as z:
        ss_xml = z.read("xl/sharedStrings.xml").decode("utf8")
        sh_xml = z.read("xl/worksheets/sheet1.xml").decode("utf8")
    ss = [
        "".join(re.findall(r"<t[^>]*>(.*?)</t>", si, re.S))
        for si in re.findall(r"<si>(.*?)</si>", ss_xml, re.S)
    ]
    satirlar = []
    for r in re.findall(r"<row[^>]*>(.*?)</row>", sh_xml, re.S):
        d = {}
        for col, attr, body in re.findall(r'<c r="([A-Z]+)\d+"([^>]*)>(.*?)</c>', r, re.S):
            v = re.search(r"<v>(.*?)</v>", body)
            if not v:
                continue
            val = v.group(1)
            if 't="s"' in attr:
                val = ss[int(val)]
            d[col] = val
        satirlar.append(d)
    if not satirlar:
        return set()
    baslik = satirlar[0]
    sutun = {ad: col for col, ad in baslik.items()}
    son_col = sutun.get("SOURCE") or max(baslik)
    sonuc = set()
    for d in satirlar[1:]:
        if d.get(sutun.get("SENSOR", "")) != "V":
            continue
        if "youtube" not in d.get(son_col, "").lower():
            continue
        sinif = d.get(sutun.get("CLASS", ""), "")
        numara = d.get(sutun.get("NUMBER", ""), "")
        if sinif and numara:
            sonuc.add((sinif, int(numara)))
    return sonuc


def bolumle(numaralar):
    """Sirali numaralari %50 egitim, %15 dogrulama, kalan test olarak boler."""
    s = sorted(numaralar)
    n = len(s)
    e = round(0.5 * n)
    d = round(0.15 * n)
    sonuc = {}
    for i, x in enumerate(s):
        sonuc[x] = "egitim" if i < e else ("dogrulama" if i < e + d else "test")
    return sonuc


def _video_isle(gorev):
    """Tek videoyu okur; (klip, kareler, satirlar) ya da atlama nedeni dondurur."""
    klip, video, mat, adim = gorev
    k = kutular(mat)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return klip, None, "acilamadi"
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if (w, h) != (G, Y):
        cap.release()
        return klip, None, f"boyut {w}x{h}"
    sayi = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    etiket_sayi = len(k[SINIFLAR[0]])
    if abs(sayi - etiket_sayi) > 2:
        cap.release()
        return klip, None, f"kare sayisi {sayi} != etiket {etiket_sayi}"
    kareler = []
    satirlar = []
    i = 0
    while True:
        ok, im = cap.read()
        if not ok:
            break
        if i % adim == 0:
            gri = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
            if gri.shape != (Y, G):
                cap.release()
                return klip, None, f"boyut {gri.shape[1]}x{gri.shape[0]}"
            sira = len(kareler)
            kareler.append(gri)
            bulundu = False
            for sinif in SINIFLAR:
                if i >= len(k[sinif]):
                    continue
                for x, y, bw, bh in k[sinif][i]:
                    satirlar.append(
                        {
                            "sira": sira,
                            "klip": klip,
                            "sinif": sinif,
                            "kare": i,
                            "x": x + bw / 2.0,
                            "y": y + bh / 2.0,
                            "cap": float(np.hypot(bw, bh)),
                        }
                    )
                    bulundu = True
            if not bulundu:
                satirlar.append(
                    {
                        "sira": sira,
                        "klip": klip,
                        "sinif": "",
                        "kare": i,
                        "x": np.nan,
                        "y": np.nan,
                        "cap": np.nan,
                    }
                )
        i += 1
    cap.release()
    return klip, (np.stack(kareler) if kareler else np.zeros((0, Y, G), np.uint8), satirlar), None


def ekle(bolum, kareler, satirlar):
    """Klibi bolume ekler; satirlarin kare numarasini bolumdeki toplam kareye gore kaydirir."""
    once = sum(len(x) for x in bolum["kareler"])
    bolum["kareler"].append(kareler)
    bolum["satirlar"].extend(s | {"sira": s["sira"] + once} for s in satirlar)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--adim", type=int, default=10)
    a = p.parse_args()
    kok = Path("data/svanstrom")
    veri = kok / "Data"
    video_dizin = veri / "Video_V"
    cikti = kok / "onbellek"
    cikti.mkdir(parents=True, exist_ok=True)
    yasak = youtube_klipleri(veri / "Video_dataset_description.xlsx")

    klipler = {}
    for video in sorted(video_dizin.glob("V_*.mp4")):
        ad = video.stem[2:]
        sinif, _, numara = ad.rpartition("_")
        if (sinif, int(numara)) in yasak:
            continue
        mat = video_dizin / f"{video.stem}_LABELS.mat"
        if not mat.exists():
            continue
        klipler.setdefault(sinif, []).append(int(numara))
    bolumler = {s: bolumle(ns) for s, ns in klipler.items()}

    gorevler = []
    for video in sorted(video_dizin.glob("V_*.mp4")):
        ad = video.stem[2:]
        sinif, _, numara = ad.rpartition("_")
        if (sinif, int(numara)) in yasak:
            continue
        mat = video_dizin / f"{video.stem}_LABELS.mat"
        if not mat.exists():
            continue
        gorevler.append((ad, video, mat, a.adim))

    sonuc = {b: {"kareler": [], "satirlar": []} for b in ("egitim", "dogrulama", "test")}
    with cf.ProcessPoolExecutor(6) as h:
        for klip, veri_, hata in h.map(_video_isle, gorevler):
            if hata:
                print(f"atlandi: {klip} ({hata})")
                continue
            sinif, _, numara = klip.rpartition("_")
            bolum = bolumler[sinif][int(numara)]
            kareler, satirlar = veri_
            ekle(sonuc[bolum], kareler, satirlar)

    for bolum, d in sonuc.items():
        dizi = np.concatenate(d["kareler"]) if d["kareler"] else np.zeros((0, Y, G), np.uint8)
        np.save(cikti / f"{bolum}.npy", dizi)
        df = pd.DataFrame(d["satirlar"], columns=["sira", "klip", "sinif", "kare", "x", "y", "cap"])
        df.to_parquet(cikti / f"{bolum}.parquet", index=False)
        kutu = df[df.sinif != ""]
        print(f"{bolum}: {df.klip.nunique()} klip, {len(dizi)} kare, {len(kutu)} kutu")
        for sinif in SINIFLAR:
            print(f"  {sinif}: {int((kutu.sinif == sinif).sum())} kutu")


if __name__ == "__main__":
    main()
