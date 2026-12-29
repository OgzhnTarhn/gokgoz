"""Arka arkaya kaydedilmis videolardan esit araliklarla kare ornekleme."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

DEFAULT_FPS = 30.0
EPS_S = 1e-6


def _open(path: str | Path) -> cv2.VideoCapture:
    """Videoyu acar; acilamazsa dosya adiyla ValueError firlatir."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        cap.release()
        raise ValueError(f"video acilamadi: {path}")
    return cap


def _fps(cap: cv2.VideoCapture) -> float:
    """Gecerli fps dondurur, yoksa varsayilani kullanir."""
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    return fps if fps > 0 else DEFAULT_FPS


def video_info(path: str | Path) -> dict[str, float]:
    """Videonun genislik, yukseklik, fps ve kare sayisini dondurur."""
    cap = _open(path)
    try:
        return {
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            "fps": _fps(cap),
            "frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        }
    finally:
        cap.release()


def sample_video(paths: list[str | Path], step_s: float) -> Iterator[tuple[float, np.ndarray]]:
    """Arka arkaya kayitlardan step_s araliklarla (t, gri kare) uretir.

    t, ilk dosyanin basindan itibaren saniyedir. Her step_s katindaki ilk kare
    (o kat veya sonrasi) alinir; grab() her karede cagrilir, retrieve() sadece
    gerekli karelerde cagrilir.
    """
    if step_s <= 0:
        raise ValueError("step_s pozitif olmali")
    offset = 0.0
    for path in paths:
        cap = _open(path)
        try:
            fps = _fps(cap)
            idx = 0
            last_pos = -1.0
            last_t = 0.0
            grabbed = 0
            next_k = 0
            next_t = 0.0
            while cap.grab():
                pos = float(cap.get(cv2.CAP_PROP_POS_MSEC)) / 1000.0
                if pos > last_pos:
                    t = pos
                else:
                    t = idx / fps
                last_pos = pos
                last_t = t
                grabbed += 1
                if t >= next_t - EPS_S:
                    ok, frame = cap.retrieve()
                    if ok and frame is not None:
                        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                        yield offset + t, gray
                    while next_t <= t + EPS_S:
                        next_k += 1
                        next_t = next_k * step_s
                idx += 1
            if grabbed == 0:
                raise ValueError(f"video kare vermedi: {path}")
            offset += last_t + 1.0 / fps
        finally:
            cap.release()
