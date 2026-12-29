"""tools/yer_veri: bolumleme, youtube klipleri ve MATLAB kutu okuma."""

import sys
import zipfile
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from yer_veri import bolumle, ekle, kutular, youtube_klipleri  # noqa: E402


def test_bolumle():
    b = bolumle(range(1, 21))
    assert len(b) == 20
    assert [k for k, v in b.items() if v == "egitim"] == list(range(1, 11))
    assert [k for k, v in b.items() if v == "dogrulama"] == list(range(11, 14))
    assert [k for k, v in b.items() if v == "test"] == list(range(14, 21))
    assert bolumle([3, 1, 2]) == {1: "egitim", 2: "egitim", 3: "test"}


def _xlsx(yol, satirlar):
    """Kucuk bir xlsx dosyasi yazar; satirlar hucre degerlerinin listesidir."""
    ss = []
    idx = {}

    def si(deger):
        if deger not in idx:
            idx[deger] = len(ss)
            ss.append(deger)
        return idx[deger]

    xml_rows = []
    for r, satir in enumerate(satirlar, 1):
        hucreler = []
        for c, deger in enumerate(satir):
            col = chr(ord("A") + c)
            if isinstance(deger, (int, float)):
                hucreler.append(f'<c r="{col}{r}"><v>{deger}</v></c>')
            else:
                hucreler.append(f'<c r="{col}{r}" t="s"><v>{si(deger)}</v></c>')
        xml_rows.append(f'<row r="{r}">{"".join(hucreler)}</row>')
    shared = "".join(f"<si><t>{s}</t></si>" for s in ss)
    with zipfile.ZipFile(yol, "w") as z:
        z.writestr(
            "xl/sharedStrings.xml",
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{shared}</sst>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>',
        )


def test_youtube_klipleri(tmp_path):
    yol = tmp_path / "d.xlsx"
    _xlsx(
        yol,
        [
            ["SENSOR", "CLASS", "NUMBER", "DISTANCE BIN", "INTER BIN NUMBER", "SOURCE"],
            ["V", "AIRPLANE", 1, "CLOSE", 1, "https://www.youtube.com/user/x"],
            ["V", "AIRPLANE", 2, "CLOSE", 1, "F450"],
            ["IR", "BIRD", 3, "CLOSE", 1, "https://www.youtube.com/user/x"],
            ["V", "DRONE", 4, "CLOSE", 1, "https://youtube.com/watch?v=abc"],
        ],
    )
    assert youtube_klipleri(yol) == {("AIRPLANE", 1), ("DRONE", 4)}


def test_youtube_klipleri_kaynaksiz(tmp_path):
    yol = tmp_path / "d.xlsx"
    _xlsx(
        yol,
        [
            ["SENSOR", "CLASS", "NUMBER", "DISTANCE BIN", "INTER BIN NUMBER"],
            ["V", "BIRD", 5, "CLOSE", 1],
        ],
    )
    assert youtube_klipleri(yol) == set()


MAT = Path("data/svanstrom/Data/Video_V/V_AIRPLANE_001_LABELS.mat")


@pytest.mark.skipif(not MAT.exists(), reason="Svanstrom veri seti yok")
def test_kutular():
    k = kutular(MAT)
    assert set(k) == {"AIRPLANE", "BIRD", "DRONE", "HELICOPTER"}
    assert len(k["AIRPLANE"]) == 327
    assert np.allclose(k["AIRPLANE"][0][0], [312, 204, 36, 24])
    assert all(len(a) == 0 for a in k["BIRD"])


def test_ekle_kare_numarasi_toplam_kareye_gore():
    bolum = {"kareler": [], "satirlar": []}
    for n in (5, 7, 3):
        kareler = np.zeros((n, 2, 2), np.uint8)
        ekle(bolum, kareler, [{"sira": 0}, {"sira": n - 1}])
    assert [s["sira"] for s in bolum["satirlar"]] == [0, 4, 5, 11, 12, 14]
