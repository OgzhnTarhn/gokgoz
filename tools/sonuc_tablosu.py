"""docs/sonuclar altindaki olcumlerden iki README'nin sonuc tablosunu uretir.

Tablo elle yazilmaz; olcum degisince belge de degisir. `--denetle` fark varsa hata verir.
Ornek: uv run python tools/sonuc_tablosu.py
"""

import argparse
import json
import re
from pathlib import Path

SONUC = Path("docs/sonuclar")
BAS, SON = "<!-- sonuc:bas -->", "<!-- sonuc:son -->"


# Uzun ifade once gelir; cevrilmemis satir kalirsa ingilizce() hata verir.
CEVIRI = {
    "3 saatte kamera yönü hatası": "Camera pointing error after 3 hours",
    "Uçuşların %10'u sahte konumlu": "10% of flights broadcast a false position",
    "Bildirilen %95 bölgenin gerçek kapsaması": "True coverage of the reported 95% region",
    "0,5° kaymayı fark etme; yanlış alarm": "Noticing a 0.5° shift; false alarms",
    "Güvenilir denen çözümde 5 mrad üstü hata": "Errors above 5 mrad among trusted solutions",
    "Eşiğin koruduğu 3 saatlik çözüm": "3-hour solutions kept by the threshold",
    "Dedektör, klasik yönteme göre (test seti)": "Detector vs. classical method (test set)",
    "4 piksel sabit etiket kaymasının bedeli": "Cost of a constant 4 px label shift",
    "16 piksel sabit etiket kaymasının bedeli": "Cost of a constant 16 px label shift",
    "Etiketi tepeye oturtmanın geri kazandırdığı": "Loss recovered by snapping labels to peaks",
    "Kimliği hiç değişmeden izlenen uçak": "Aircraft tracked without an identity switch",
    "Filtrenin dürüstlüğü (NEES / serbestlik)": "Filter consistency (NEES / degrees of freedom)",
    "Gerçek dizide takip, tek kareye göre (test)": "Tracking vs. single frames, real sequences (test)",
    "Gerçek dizide tek kimlikle izlenen hedef": "Targets kept under one identity, real sequences",
    "C++ ile Python farkı": "C++ vs. Python difference",
    "2448x2048 kare, 4 çekirdek, p95": "2448x2048 frame, 4 cores, p95",
    "tam model": "full model", "hızlı model": "fast model", "üst sınır": "upper bound",
    "**tutmadı**": "**failed**", "geçti": "passed", "medyan": "median", "merkez": "centre",
    "köşe": "corner", "kuzey": "north", "güney": "south", "çözümde": "solutions,",
    "en az": "at least", "puan fark": "points", "puan": "points", "uçak": "aircraft",
    "gün": "days", " ve ": " vs. ",
}  # fmt: skip


def ingilizce(satir):
    """Turkce tablo satirini cevirir; sayi yazimini da Ingilizceye uydurur."""
    for tr, en in CEVIRI.items():
        satir = satir.replace(tr, en)
    satir = re.sub(r"(\d),(\d)", r"\1.\2", satir)
    satir = re.sub(r"%(\d[\d.]*(?:-\d+)?)", r"\1%", satir)
    if kalan := re.search("[çğıöşüÇĞİÖŞÜ]", satir):
        raise SystemExit(f"cevirisi eksik satir ({kalan[0]!a}): {satir!a}")
    return satir


def s(v, n=2):
    return f"{v:.{n}f}".replace(".", ",")


def yuzde(v, n=1):
    return "%" + s(100 * v, n)


def oku(ad):
    yol = SONUC / f"{ad}.json"
    return json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else None


def satirlar():
    def ekle(kod, ne, olcut, deger, gecti):
        cikti.append(
            f"| {kod} | {ne} | {olcut} | {deger} | {'geçti' if gecti else '**tutmadı**'} |"
        )

    cikti = []
    if v := oku("kalibrasyon_dogrula"):
        k = v["yon0_saat3_sahte0.0"]
        a, b = k["medyan_mrad"], k["denemelerin_p90_mrad"]
        ekle("K-a", "3 saatte kamera yönü hatası", "medyan ≤ 1,0; p90 ≤ 2,5 mrad",
             f"{s(a)}; {s(b)} mrad", a <= 1 and b <= 2.5)  # fmt: skip
        if y := oku("kalibrasyon_sure"):
            m = y["yon0_saat3_sahte0.1"]["medyan_mrad"]
            ekle(
                "K-b",
                "Uçuşların %10'u sahte konumlu",
                "medyan ≤ 1,5 mrad",
                f"{s(m)} mrad",
                m <= 1.5,
            )
        c = [k["kapsama_merkez"][0], k["kapsama_kose"][0]]
        ekle("K-c", "Bildirilen %95 bölgenin gerçek kapsaması", "%90-99",
             f"merkez {yuzde(c[0])}, köşe {yuzde(c[1])}", all(0.9 <= x <= 0.99 for x in c))  # fmt: skip
    if v := oku("kalibrasyon_saglik"):
        m, y = v["kayma_0.5"]["ucak_medyan"], v["kaymasiz"]
        ekle("K-d", "0,5° kaymayı fark etme; yanlış alarm", "≤ 5 uçak; ≤ 1 / 7 gün",
             f"{s(m, 0)} uçak; {s(y['yedi_gunde'])} (üst sınır {s(y['yedi_gunde_ust_sinir_95'])})",
             m <= 5 and y["yedi_gunde"] <= 1)  # fmt: skip
    if v := oku("kalibrasyon_guven"):
        n = sum(x["guvenilir"] for x in v.values())
        k = sum(x["guvenilir_yanlis"] for x in v.values())
        ekle("G-a", "Güvenilir denen çözümde 5 mrad üstü hata", "≤ %1", f"{n} çözümde {k}",
             k <= 0.01 * n)  # fmt: skip
        u = {y: v[f"yon{y}_saat3_sahte0.0"] for y in (0, 180, 225, 270)}
        o = {y: x["guvenilir"] / x["cozulen"] for y, x in u.items()}
        g = min(o[y] for y in (180, 225, 270))
        ekle("G-b", "Eşiğin koruduğu 3 saatlik çözüm", "kuzey ≥ %95; güney ≥ %80",
             f"{yuzde(o[0], 0)}; en az {yuzde(g, 0)}", o[0] >= 0.95 and g >= 0.8)  # fmt: skip
    if v := oku("etiket_test"):
        k, f = v["kosullar"], v["temizden_kayip"]
        t, h = k["temiz"]["recall_8px"], k["tophat"]["recall_8px"]
        ekle("D-a", "Dedektör, klasik yönteme göre (test seti)", "≥ 10 puan fark",
             f"{yuzde(t)} ve {yuzde(h)}", t - h >= 0.1)  # fmt: skip
        x = f["sabit4"]["fark_puan"]
        ekle("H1", "4 piksel sabit etiket kaymasının bedeli", "< 5 puan", f"{s(x, 1)} puan", x < 5)
        x = f["sabit16"]["fark_puan"]
        ekle(
            "H2", "16 piksel sabit etiket kaymasının bedeli", "> 20 puan", f"{s(x, 1)} puan", x > 20
        )
        g = 1 - f["sabit16+tepe"]["fark_puan"] / x if x else 0
        ekle("H3", "Etiketi tepeye oturtmanın geri kazandırdığı", "≥ %50", yuzde(g, 0), g >= 0.5)
    if v := oku("izleme"):
        k = v["pd0.8_yanlis1"]
        ekle("T-a", "Kimliği hiç değişmeden izlenen uçak", "≥ %90", yuzde(k["tek_kimlik_orani"]),
             k["tek_kimlik_orani"] >= 0.9)  # fmt: skip
        ekle("T-b", "Filtrenin dürüstlüğü (NEES / serbestlik)", "0,8-1,25", s(k["nees_bolu_sd"]),
             0.8 <= k["nees_bolu_sd"] <= 1.25)  # fmt: skip
    if v := oku("dizi_test"):
        t, d, f = v["takip_recall"], v["dedektor_recall"], v["fark"]
        ekle("S-a", "Gerçek dizide takip, tek kareye göre (test)", "≥ 5 puan fark",
             f"{yuzde(t)} ve {yuzde(d)}", f >= 0.05)  # fmt: skip
        k = v["kimlik"]
        o = k["tek_kimlik"] / k["izlenen"] if k["izlenen"] else 0
        ekle("S-b", "Gerçek dizide tek kimlikle izlenen hedef", "≥ %80",
             f"{yuzde(o, 0)} ({k['tek_kimlik']}/{k['izlenen']})", o >= 0.8)  # fmt: skip
    for ad, kod in (("cpp", "tam model"), ("cpp_hizli", "hızlı model")):
        if v := oku(ad):
            a, b = v["en_buyuk_konum_farki_px"], v["en_buyuk_puan_farki"]
            ekle("C-a", f"C++ ile Python farkı ({kod})", "≤ 0,1 px; ≤ 0,001",
                 f"{s(a, 4)} px; {s(b, 5)}", a <= 0.1 and b <= 1e-3 and v["eslesmeyen"] == 0)  # fmt: skip
            p = v["sure"]["p95_ms"]
            ekle(
                "C-b",
                f"2448x2048 kare, 4 çekirdek, p95 ({kod})",
                "≤ 250 ms",
                f"{s(p, 0)} ms",
                p <= 250,
            )
    return cikti


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--denetle", action="store_true")
    denetle = a.parse_args().denetle
    tr = satirlar()
    dosyalar = {
        "README.md": ("| Kod | Ölçüm | Ölçüt | Sonuç | |", tr),
        "README.en.md": ("| Code | Measurement | Criterion | Result | |", map(ingilizce, tr)),
    }
    for ad, (baslik, govde) in dosyalar.items():
        yol, tablo = Path(ad), "\n".join([baslik, "|---|---|---|---|---|", *govde])
        eski = yol.read_text(encoding="utf-8")
        yeni = re.sub(f"{BAS}.*?{SON}", lambda _, t=tablo: f"{BAS}\n{t}\n{SON}", eski, flags=re.S)
        if denetle and yeni != eski:
            raise SystemExit(
                f"{ad} tablosu olcumlerle uyusmuyor: tools/sonuc_tablosu.py calistirin"
            )
        yol.write_text(yeni, encoding="utf-8", newline="\n")
    print(f"{len(tr)} satir, {len(dosyalar)} dosya")


if __name__ == "__main__":
    main()
