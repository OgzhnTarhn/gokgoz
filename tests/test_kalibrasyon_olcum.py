"""tools/kalibrasyon_olcum.py: ADR 10 ozeti ve dedektor oranlari."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("olcum", ROOT / "tools/kalibrasyon_olcum.py")
olcum = importlib.util.module_from_spec(spec)
spec.loader.exec_module(olcum)


def test_rates_come_from_the_measured_file(monkeypatch):
    monkeypatch.chdir(ROOT)
    o = olcum.dedektor_oranlari(30.0)
    k = json.loads(olcum.DEDEKTOR.read_text(encoding="utf-8"))["kosullar"]["temiz_w8"]
    assert o.recall[0] == k["recall_8px_boyut_0-8"] < o.recall[1] < o.recall[2]
    assert o.false_per_frame == pytest.approx(0.1 * 3840 * 2160 / (2448 * 2048))
    assert o.cluster_s == 30.0


def deneme(medyan, guvenilir=True):
    ortak = {"saat": 3, "gecis": [[5.0, False], [9.0, True]], "sahte_iz": 3}
    if medyan is None:
        return ortak | {"bulundu": False}
    return ortak | {
        "bulundu": True, "yakinsadi": True, "medyan": medyan, "p90": medyan, "ucak": 5, "yanlis": 0,
        "guvenilir": guvenilir, "merkez_m2": 1.0, "kose_m2": 1.0, "bildirilen_mrad": 0.5,
    }  # fmt: skip


def test_unsolved_trials_count_as_failures():
    z = olcum.zincir_ozeti([deneme(0.4), deneme(0.6), deneme(6.0), deneme(None)])
    assert z["hepsi_medyan_mrad"] == 0.6 and z["hepsi_p90_mrad"] is None
    assert z["medyan_mrad"] == 0.6 and z["cozulen"] == 3
    assert z["guvenilir"] == 3 and z["guvenilir_yanlis"] == 1
    assert z["ize_donusen_gecis"] == {"4-8": [0, 4], "8-16": [4, 4], "16+": [0, 0]}
    assert z["saatte_sahte_iz"] == 1.0
    json.dumps(z, allow_nan=False)


def test_all_trials_unsolved():
    z = olcum.zincir_ozeti([deneme(None)] * 3)
    assert z["cozulen"] == 0 and z["hepsi_medyan_mrad"] is None
