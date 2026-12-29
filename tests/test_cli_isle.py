"""gokgoz isle: arguman denetimi ve konumun ciktiya sizmamasi."""

import json

import cv2
import numpy as np
import pytest

from gokgoz import cli, field, simulate

ARGS = ["--yon", "10", "--egim", "28", "--ucus", "yok.parquet"]


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("GOKGOZ_LAT", "12.345678")
    monkeypatch.setenv("GOKGOZ_LON", "98.765432")


def test_zone_is_required(env):
    with pytest.raises(SystemExit):
        cli.main(["isle", "v.mp4", "--baslangic", "2026-12-30T10:00:05", *ARGS])


def test_site_is_required(monkeypatch):
    monkeypatch.delenv("GOKGOZ_LAT", raising=False)
    with pytest.raises(SystemExit):
        cli.main(["isle", "v.mp4", "--baslangic", "2026-12-30T10:00:05+03:00", *ARGS])


def test_report_is_written_without_location(env, monkeypatch, tmp_path, capsys):
    video = tmp_path / "v.mp4"
    w = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 5, (160, 96))
    for _ in range(15):
        w.write(np.full((96, 160, 3), 120, np.uint8))
    w.release()
    monkeypatch.setattr(field, "load_detector", lambda _: lambda g: np.zeros((0, 3)))
    monkeypatch.setattr(simulate, "load_flights", lambda *_: [])
    out = tmp_path / "sonuc"
    cli.main(["isle", str(video), "--baslangic", "2026-12-30T10:00:05+03:00", *ARGS,
              "--cikti", str(out)])  # fmt: skip
    text = (out / "rapor.json").read_text(encoding="utf-8")
    assert json.loads(text)["guvenilir"] is False
    assert len(np.load(out / "tespit.npz")["t"]) == 3
    seen = text + capsys.readouterr().out
    assert "12.34" not in seen and "98.76" not in seen
