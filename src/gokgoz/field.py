"""Saha videosundan kalibrasyona: tespit, piksel izi, kalibrasyon ve guven karari."""

from dataclasses import dataclass, replace

import numpy as np

from gokgoz.calibrate import (
    Calibration,
    Prior,
    Track,
    calibrate,
    direction_covariance,
    refine,
    reported_sigma,
    trustworthy,
)
from gokgoz.camera import focal_from_hfov
from gokgoz.health import flight_offset
from gokgoz.pixtrack import build_tracks
from gokgoz.scene import SceneMonitor, SceneReference
from gokgoz.weaklink import link_weak

MIN_AIRCRAFT, MAX_SIGMA = 3, 2e-3  # ADR 5
LINKERS = {"ardisik": build_tracks, "seyrek": link_weak}  # ADR 12
INSIDE_95 = 5.99  # iki serbestlikli ki-kare %95 siniri
MOVE_MARGIN_S = 60.0  # oynama en gec bu kadar sonra fark edilir; oncesi guvenli sayilir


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


class SceneWatch:
    """Cekim boyunca duragan manzaraya bakar; kamera oynadiysa zamanini tutar.

    Ilk goruntulerden yalniz kenar bilgisi saklanir, goruntu saklanmaz.
    """

    def __init__(self, scenery, step_s=10.0, images=5, limit_px=2.0):
        self.scenery, self.step_s, self.images, self.limit_px = scenery, step_s, images, limit_px
        self.moved_at: float | None = None
        self.shift_px = 0.0
        self.usable = False
        self._first: list[np.ndarray] = []
        self._monitor: SceneMonitor | None = None
        self._next = -np.inf

    def watch(self, frames):
        """Kareleri oldugu gibi gecirir, arada bir manzarayi olcer."""
        for t, gray in frames:
            self.look(t, gray)
            yield t, gray

    def look(self, t, gray):
        """Sirasi geldiyse manzarayi olcer."""
        if t >= self._next and self.moved_at is None:
            self._next = t + self.step_s
            self._look(t, gray)

    def _look(self, t, gray):
        if self._monitor is None:
            self._first.append(gray)
            if len(self._first) == self.images:
                ref = SceneReference(self._first, self.scenery)
                self._first = []
                self.usable = len(ref.blocks) >= 3
                self._monitor = SceneMonitor(ref, limit_px=self.limit_px)
        elif self.usable:
            state = self._monitor.update(gray)
            if state.status == "shifted":
                self.moved_at, self.shift_px = t, state.shift_px

    def note(self) -> str:
        """Rapora yazilacak durum."""
        if self.moved_at is not None:
            return f"kamera {self.moved_at:.0f}. saniyede {self.shift_px:.1f} piksel kaymış bulundu"
        if not self.usable:
            return "denetlenemedi: manzara yeterince belirgin değil ya da kayıt çok kısa"
        return "kamera oynamadı"


def held_out_check(tracks, flights, cal, prior, site_h) -> dict | None:
    """ADR 11: her ucagi sirayla disarida birakip kalanlarla cozer, onun yon hatasini olcer.

    Aykiri diye atilan ucaklar da olculur. Yeterli ucak yoksa None.
    """
    by_track, by_name = {t.id: t for t in tracks}, {f.icao: f for f in flights}

    def pairs(names):
        return [(by_track[t], by_name[n]) for t, n in names]

    def aircraft(pair):
        return pair[1].icao.split("_")[0]

    used, everything = pairs(cal.used), pairs(cal.used + cal.rejected)
    errors, expected, inside, unsolved = [], [], 0, 0
    start = np.append(cal.p, cal.tau)
    for name in sorted({aircraft(p) for p in everything}):
        rest = [p for p in used if aircraft(p) != name]
        if len({aircraft(p) for p in rest}) < MIN_AIRCRAFT:
            continue
        mine = [p for p in everything if aircraft(p) == name]
        track, flight = max(mine, key=lambda p: len(p[0].t))
        c = refine(rest, prior, site_h=site_h, start=start)
        off = flight_offset(track, flight, c, site_h=site_h) if c.converged else None
        if off is None:
            unsolved += 1
            continue
        cov = off.cov + direction_covariance(c, np.median(track.px, axis=0))[0]
        errors.append(float(np.linalg.norm(off.offset)))
        expected.append(float(np.sqrt(np.trace(cov))))
        inside += bool(off.offset @ np.linalg.solve(cov, off.offset) <= INSIDE_95)
    if not errors and not unsolved:
        return None
    out = {"ucak": len(errors), "cozulemeyen": unsolved, "bolge_icinde": inside}
    if errors:
        out |= {
            "hata_medyan_mrad": round(float(np.median(errors)) * 1e3, 2),
            "hata_en_buyuk_mrad": round(max(errors) * 1e3, 2),
            "beklenen_medyan_mrad": round(float(np.median(expected)) * 1e3, 2),
        }
    return out


@dataclass
class FieldResult:
    tracks: list[Track]
    calibration: Calibration | None
    trusted: bool
    used_until: float | None = None  # kamera oynadiysa kullanilan son saniye
    held_out: dict | None = None  # ayrilan ucaklarla olculen hata, ADR 11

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
        if self.used_until is not None:
            out["kullanilan_sure_s"] = round(self.used_until, 1)
        c = self.calibration
        if c is None:
            return out
        yaw, pitch, roll = np.degrees(c.p[:3])
        return out | {
            "eslesen_ucak": len(c.used),
            "reddedilen": len(c.rejected),
            "eslesmeyen_iz": len(self.tracks) - len(c.used) - len(c.rejected),
            "ayrilan_ucak": self.held_out,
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


def process(detections, start_unix, width, height, yaw, pitch, hfov, flights, site_h,
            moved_at=None, linker="ardisik"):  # fmt: skip
    """Tespitlerden (saniye, kayit basindan) kalibrasyona. Acilar radyan, yon kuzeyden saat yonu.

    moved_at verilirse yalniz kamera oynamadan onceki bolum kullanilir.
    linker: LINKERS adlarindan biri; "seyrek" kucuk ucaklar icindir ve henuz olculmedi.
    """
    until = None
    if moved_at is not None:
        until = max(0.0, moved_at - MOVE_MARGIN_S)
        detections = [(t, d) for t, d in detections if t < until]
    found = LINKERS[linker](detections, width, height)
    tracks = [replace(t, t=np.asarray(t.t) + start_unix) for t in found]
    cal = check = None
    if len(tracks) >= 2:
        lo, hi = min(t.t[0] for t in tracks) - 120, max(t.t[-1] for t in tracks) + 120
        near = [f for f in flights if f.t[-1] >= lo and f.t[0] <= hi]
        prior = Prior.rough(yaw, pitch, focal_from_hfov(width, hfov), width, height)
        if near:
            cal = calibrate(tracks, near, prior, site_h=site_h)
        if cal is not None:
            check = held_out_check(tracks, near, cal, prior, site_h)
    return FieldResult(tracks, cal, trustworthy(cal, MIN_AIRCRAFT, MAX_SIGMA), until, check)
