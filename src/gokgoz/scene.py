"""Sabit kameranin sahne kaymasini statik manzaradan olcer (OpenCV + numpy)."""

from dataclasses import dataclass

import cv2
import numpy as np


def edges(gray: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Kenar buyuklugunu yerel olarak normalize eder; isik ve kontrast farkini siler."""
    img = np.asarray(gray, dtype=np.float32)
    if img.ndim != 2:
        raise ValueError("gray 2 boyutlu olmali")
    blur = cv2.GaussianBlur(img, (0, 0), sigmaX=1.0, sigmaY=1.0)
    gx = cv2.Sobel(blur, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(blur, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    local = cv2.boxFilter(mag, cv2.CV_32F, (31, 31), normalize=True)
    norm = np.clip(mag / (local + 4.0), 0.0, 4.0)

    m = np.asarray(mask, dtype=np.uint8)
    kernel = np.ones((5, 5), dtype=np.uint8)
    eroded = cv2.erode(m, kernel, iterations=1)
    feather = cv2.GaussianBlur(eroded.astype(np.float32), (0, 0), sigmaX=3.0, sigmaY=3.0)
    return (norm * feather).astype(np.float32)


@dataclass(frozen=True)
class SceneShift:
    """Referanstan bu kareye sahne kaymasi (px); dx pozitif = sahne saga kaydi."""

    dx: float
    dy: float
    spread: float
    blocks: int
    valid: bool


class SceneReference:
    """Statik manzaranin kenar medyani ve guvenilir blok listesi."""

    def __init__(self, images: list[np.ndarray], mask: np.ndarray, block: int = 128) -> None:
        if not images:
            raise ValueError("en az bir goruntu gerekli")
        stack = np.stack([edges(img, mask) for img in images], axis=0)
        self.reference = np.median(stack, axis=0).astype(np.float32)
        self.mask = np.asarray(mask, dtype=bool)
        self.block = int(block)
        self._window = cv2.createHanningWindow((self.block, self.block), cv2.CV_32F)

        h, w = self.reference.shape
        m = self.mask.astype(np.float32)
        candidates: list[tuple[float, int, int]] = []
        for y in range(0, h, self.block):
            for x in range(0, w, self.block):
                y1 = min(y + self.block, h)
                x1 = min(x + self.block, w)
                if y1 - y < 8 or x1 - x < 8:
                    continue
                cover = float(m[y:y1, x:x1].mean())
                if cover < 0.3:
                    continue
                std = float(self.reference[y:y1, x:x1].std())
                if std < 0.15:
                    continue
                candidates.append((std, y, x))
        candidates.sort(key=lambda t: -t[0])
        self.blocks: list[tuple[int, int]] = [(y, x) for _, y, x in candidates[:40]]

    def measure(self, gray: np.ndarray, min_response: float = 0.08) -> SceneShift:
        """Bu karenin referansa gore kaymasini blok faz korelasyonuyla olcer."""
        cur = edges(gray, self.mask)
        h, w = self.reference.shape
        b = self.block
        max_shift = b / 4.0
        shifts: list[tuple[float, float]] = []
        for y, x in self.blocks:
            y1 = min(y + b, h)
            x1 = min(x + b, w)
            bh, bw = y1 - y, x1 - x
            win = self._window if (bh, bw) == (b, b) else cv2.createHanningWindow(
                (bw, bh), cv2.CV_32F
            )
            ref_blk = self.reference[y:y1, x:x1] * win
            cur_blk = cur[y:y1, x:x1] * win
            (dx, dy), response = cv2.phaseCorrelate(ref_blk, cur_blk)
            if response < min_response:
                continue
            if abs(dx) > max_shift or abs(dy) > max_shift:
                continue
            shifts.append((float(dx), float(dy)))

        n_ref = len(self.blocks)
        if not shifts:
            return SceneShift(float("nan"), float("nan"), float("nan"), 0, False)

        arr = np.asarray(shifts, dtype=np.float64)
        med = np.median(arr, axis=0)
        dist = np.hypot(arr[:, 0] - med[0], arr[:, 1] - med[1])
        keep = dist <= 1.0
        arr = arr[keep]
        if arr.shape[0] == 0:
            return SceneShift(float("nan"), float("nan"), float("nan"), 0, False)
        med = np.median(arr, axis=0)
        mad = np.median(np.abs(arr - med), axis=0)
        spread = float(1.4826 * max(mad[0], mad[1]))
        valid = arr.shape[0] >= max(3, 0.3 * n_ref) and arr.shape[0] >= 0.5 * len(shifts)
        if not valid:
            return SceneShift(float("nan"), float("nan"), spread, int(arr.shape[0]), False)
        return SceneShift(float(med[0]), float(med[1]), spread, int(arr.shape[0]), True)


class SceneMonitor:
    """Ardisik gecerli kaymalardan sahne kaymasi durumunu uretir."""

    def __init__(
        self,
        reference: SceneReference,
        limit_px: float = 2.0,
        need: int = 3,
        window: int = 5,
    ) -> None:
        self.reference = reference
        self.limit_px = float(limit_px)
        self.need = int(need)
        self.window = int(window)
        self._shifts: list[tuple[float, float]] = []
        self._zero = (0.0, 0.0)

    def reset(self) -> None:
        """Biriken kaymalari temizler."""
        self._shifts.clear()

    def rebase(self) -> None:
        """Su anki konumu yeni sifir sayar; alarmdan ve yeniden kalibrasyondan sonra cagrilir."""
        if self._shifts:
            dx, dy = np.median(np.asarray(self._shifts), axis=0)
            self._zero = (self._zero[0] + float(dx), self._zero[1] + float(dy))
        self.reset()

    def update(self, gray: np.ndarray) -> "SceneState":
        """Yeni kareyi olcer ve durumu gunceller."""
        shift = self.reference.measure(gray)
        if shift.valid:
            self._shifts.append((shift.dx - self._zero[0], shift.dy - self._zero[1]))
            if len(self._shifts) > self.window:
                self._shifts = self._shifts[-self.window :]
        if len(self._shifts) < self.need:
            return SceneState("unknown", 0.0, shift)
        arr = np.asarray(self._shifts, dtype=np.float64)
        med = np.median(arr, axis=0)
        norm = float(np.hypot(med[0], med[1]))
        far = np.hypot(arr[:, 0] - med[0], arr[:, 1] - med[1])
        big = np.hypot(arr[:, 0], arr[:, 1]) > self.limit_px
        near = far <= 1.5
        if norm > self.limit_px and int(np.sum(big & near)) >= self.need:
            status = "shifted"
        else:
            status = "ok"
        return SceneState(status, norm, shift)


@dataclass(frozen=True)
class SceneState:
    """Monitor ciktisi: durum, medyan kayma normu ve son olcum."""

    status: str
    shift_px: float
    shift: SceneShift
