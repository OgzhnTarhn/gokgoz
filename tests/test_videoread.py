"""Tests for gokgoz.videoread: sampling across back-to-back videos."""

import cv2
import numpy as np
import pytest

from gokgoz.videoread import sample_video, video_info

W, H, FPS, N = 160, 120, 10, 25


def _write(path, start):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    assert writer.isOpened()
    for i in range(N):
        val = (start + i) * 8 % 256
        frame = np.full((H, W, 3), val, dtype=np.uint8)
        writer.write(frame)
    writer.release()


def test_sample_across_files(tmp_path):
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    _write(a, 0)
    _write(b, N)
    samples = list(sample_video([a, b], 0.5))
    times = [t for t, _ in samples]
    expected = [0.5 * k for k in range(len(times))]
    assert len(times) == 10
    assert times == pytest.approx(expected, abs=0.06)
    for _, gray in samples:
        assert gray.shape == (H, W)
        assert gray.dtype == np.uint8
    # dosya sinirindan sonraki ilk kare ikinci dosyadan gelmeli
    assert samples[5][1].mean() > samples[4][1].mean()


def test_video_info(tmp_path):
    a = tmp_path / "a.mp4"
    _write(a, 0)
    info = video_info(a)
    assert (info["width"], info["height"]) == (W, H)
    assert info["fps"] == pytest.approx(FPS, abs=0.1)
    assert info["frames"] == N


def test_missing_file_raises(tmp_path):
    with pytest.raises(ValueError, match="yok.mp4"):
        list(sample_video([tmp_path / "yok.mp4"], 0.5))
    with pytest.raises(ValueError, match="yok.mp4"):
        video_info(tmp_path / "yok.mp4")
