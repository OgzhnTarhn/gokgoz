"""Saha videosundan kalibrasyona: tespit, piksel izi, kalibrasyon ve guven karari."""

from dataclasses import dataclass, replace

import numpy as np

from gokgoz.calibrate import Calibration, Prior, Track, calibrate, reported_sigma, trustworthy
from gokgoz.camera import focal_from_hfov
from gokgoz.pixtrack import build_tracks

MIN_AIRCRAFT, MAX_SIGMA = 3, 2e-3  # ADR 5


def load_detector(weights, width=8, device=None):
    """Egitilmis agi yukler; gri goruntuden (N, 3) x, y, puan dondurur."""
    import torch

    from gokgoz.detector import PointNet, decode

    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    net = PointNet(width).to(device)
    net.load_state_dict(torch.load(weights, weights_only=True, map_location=device))
    net.eval()

    @torch.no_grad()
    def detect(gray):
        h, w = gray.shape[0] // 16 * 16, gray.shape[1] // 16 * 16
        x = torch.from_numpy(np.ascontiguousarray(gray[:h, :w])).to(device)
        with torch.autocast(device, enabled=device == "cuda"):
            out = net(x[None, None].float() / 255)
        return decode(out.float(), k=50)[0]

    return detect


def detect_frames(frames, detector, mask=None, min_score=0.3):
    """Kareleri tarar; dusuk puanli ve maske disi (mask=False) tespitleri atar."""
    out = []
    for t, gray in frames:
        det = np.asarray(detector(gray), dtype=float).reshape(-1, 3)
        det = det[det[:, 2] >= min_score]
        if mask is not None and len(det):
            x = np.clip(det[:, 0].astype(int), 0, mask.shape[1] - 1)
            y = np.clip(det[:, 1].astype(int), 0, mask.shape[0] - 1)
            det = det[mask[y, x]]
        out.append((t, det))
    return out


@dataclass
class FieldResult:
    tracks: list[Track]
    calibration: Calibration | None
    trusted: bool

    def reason(self) -> str:
        c = self.calibration
        if self.trusted:
            return "kalibrasyon güvenilir"
        if c is None:
            why = "izler uçuşlarla eşleşmedi"
        elif not c.converged:
            why = "çözüm oturmadı"
        elif len(c.used) < MIN_AIRCRAFT:
            why = f"yalnız {len(c.used)} uçak eşleşti, en az {MIN_AIRCRAFT} gerekir"
        else:
            why = "yön belirsizliği 2 mrad'dan büyük"
        return f"kalibrasyon kullanılamaz: {why}; daha uzun kayıt gerekir"

    def report(self) -> dict:
        """JSON'a yazilabilir ozet. Konum icermez; ama yon, saat ve ucak kimligi birlikte
        konumu ele verebilir, bu yuzden rapor da git disinda tutulur."""
        out = {
            "guvenilir": self.trusted,
            "karar": self.reason(),
            "iz_sayisi": len(self.tracks),
            "eslesen_ucak": 0,
        }
        c = self.calibration
        if c is None:
            return out
        yaw, pitch, roll = np.degrees(c.p[:3])
        return out | {
            "eslesen_ucak": len(c.used),
            "reddedilen": len(c.rejected),
            "bildirilen_sigma_mrad": round(reported_sigma(c) * 1e3, 3),
            "rms_px": round(float(c.rms_px), 2),
            "saat_farki_s": round(float(c.tau), 3),
            "kamera": {
                "yon_deg": round(float(yaw % 360), 3),
                "egim_deg": round(float(pitch), 3),
                "yatiklik_deg": round(float(roll), 3),
                "odak_px": round(float(c.p[3]), 1),
                "k1": round(float(c.p[6]), 4),
            },
            "eslesmeler": [list(m) for m in c.used],
        }


def process(detections, start_unix, width, height, yaw, pitch, hfov, flights, site_h):
    """Tespitlerden (saniye, kayit basindan) kalibrasyona. Acilar radyan, yon kuzeyden saat yonu."""
    tracks = [
        replace(t, t=np.asarray(t.t) + start_unix) for t in build_tracks(detections, width, height)
    ]
    cal = None
    if len(tracks) >= 2:
        lo, hi = min(t.t[0] for t in tracks) - 120, max(t.t[-1] for t in tracks) + 120
        near = [f for f in flights if f.t[-1] >= lo and f.t[0] <= hi]
        prior = Prior.rough(yaw, pitch, focal_from_hfov(width, hfov), width, height)
        if near:
            cal = calibrate(tracks, near, prior, site_h=site_h)
    return FieldResult(tracks, cal, trustworthy(cal, MIN_AIRCRAFT, MAX_SIGMA))
