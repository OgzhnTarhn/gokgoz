"""Saha kaydindan operator ekraninin oynattigi oturum dosyasini uretir."""

import numpy as np

from gokgoz.calibrate import MAX_GAP, direction_covariance, reported_sigma
from gokgoz.camera import in_image, project, unproject
from gokgoz.geo import azel_to_unit, enu_to_azel
from gokgoz.identify import Identifier
from gokgoz.motion import MotionHint
from gokgoz.tracker import Tracker, TrackerConfig

LATENCY_S = 0.1  # ADS-B konumunun ortalama gecikmesi (NuisanceSigma.latency_mean)
SHOWN = ("known", "unknown", "ambiguous", "unverified")


def _round(a, n):
    return [round(float(v), n) for v in np.ravel(a)]


def sky_grid(p, width, height):
    """Kestirilen kamerayla goruntuye dusen azimut ve yukseklik cizgileri."""
    w, h = width, height
    corners = np.array([[0, 0], [w, 0], [0, h], [w, h], [w / 2, 0], [w / 2, h]], float)
    az, el, _ = enu_to_azel(unproject(p, corners))
    mid = float(p[0])
    az = np.degrees(mid + np.mod(az - mid + np.pi, 2 * np.pi) - np.pi)
    lo, hi = np.floor(az.min() / 10) * 10, np.ceil(az.max() / 10) * 10
    lines = [("az", v, np.full(75, v), np.arange(75.0)) for v in np.arange(lo, hi + 1, 10)]
    span = np.arange(az.min() - 5, az.max() + 5, 1.0)
    lines += [("el", v, span, np.full(len(span), v)) for v in np.arange(10.0, 70, 10)]
    out = []
    for kind, value, a, e in lines:
        px, ok = project(p, azel_to_unit(np.radians(a), np.radians(e)))
        ok &= in_image(px, width, height)
        if ok.sum() > 2:
            degree = int(value) % 360 if kind == "az" else int(value)
            out.append({"tur": kind, "derece": degree, "px": [_round(c, 0) for c in px[ok]]})
    return out


def _aircraft(flights, when):
    out = []
    for tr in flights:
        if tr.t[0] <= when <= tr.t[-1]:
            enu, _, sigma, ok = tr.at(np.array([when]), MAX_GAP)
            if ok[0]:
                s = float(sigma[0]) if np.isfinite(sigma[0]) else 60.0
                out.append({"icao": tr.icao, "enu": enu[0], "sigma_m": max(s, 45.0)})
    return out


class Engine:
    """Tek kareyi isler: takip, kimlik, hareket ipucu. Toplu kayit ve canli izleme ortak kullanir.

    Kare ve olaylar ui/lib/oturum.ts bicimindedir.
    """

    def __init__(self, cal, step, identifier=None):
        self.cal = cal
        self.tracker = Tracker(cal.p, TrackerConfig(max_coast_s=max(3.0, 4 * step)))
        self.identifier = identifier or Identifier(sigma_latency=0.35)
        self.motion = MotionHint()
        self.cov = max(float(np.trace(direction_covariance(cal, cal.p[4:6])[0]) / 2), 1e-7)
        self.tracks: list = []
        self._status: dict = {}
        self._had_adsb, self._health = True, "no_data"

    def step(self, t, det, near, adsb_time, has_adsb, health):
        """(kare, olaylar). near: o andaki ucaklar; health: [durum, kayma derece, ucus sayisi]."""
        events = []

        def event(kind, **more):
            events.append({"t": round(float(t), 2), "tur": kind, **more})

        if health[0] != self._health:
            self._health = health[0]
            event("saglik", durum=health[0], kayma_derece=health[1], ucak=health[2])
        if has_adsb != self._had_adsb:
            self._had_adsb = has_adsb
            event("adsb", durum="geldi" if has_adsb else "koptu")
        det = np.asarray(det, dtype=float).reshape(-1, 3)
        self.tracks = self.tracker.step(t, det[:, :2])
        ids = self.identifier.update(
            t, self.tracks, near, adsb_time, dir_cov=self.cov, calibrated=health[0] != "shifted"
        )
        hints = self.motion.update(t, self.tracks)
        self._status = {k: self._status.get(k) for k in ids}
        distance = {a["icao"]: float(np.linalg.norm(a["enu"])) for a in near}
        rows = []
        for trk in self.tracks:
            who = ids[trk.id]
            if who.status in SHOWN and who.status != self._status[trk.id]:
                if "unknown" in (who.status, self._status[trk.id]):
                    event("kimlik", iz=trk.id, durum=who.status)
                self._status[trk.id] = who.status
            px, ok = project(self.cal.p, azel_to_unit(trk.x[0], trk.x[1])[None])
            if not ok[0]:
                continue
            rows.append([
                trk.id, *_round(px[0], 1), *_round(np.degrees(trk.x[:2]), 2),
                *_round(np.degrees(trk.x[2:]), 4),
                round(float(np.sqrt(np.trace(trk.P[:2, :2])) * self.cal.p[3]), 1), who.status,
                (who.icao or "").split("_")[0] or None,
                round(distance[who.icao] / 1000, 1) if who.icao in distance else None,
                hints[trk.id],
            ])  # fmt: skip
        frame = {"t": round(float(t), 2), "iz": rows, "adsb": has_adsb, "saglik": health}
        return frame, events


def header(cal, width, height, clock, step, hours):
    """Oturum dosyasinin kareler disindaki bolumu."""
    return {
        "benzetim": False, "genislik": width, "yukseklik": height, "adim": step,
        "baslangic": clock, "izgara": sky_grid(cal.p, width, height),
        "kalibrasyon": {
            "ucak": len(cal.used), "sure_saat": round(hours, 2),
            "belirsizlik_derece": round(float(np.degrees(reported_sigma(cal))), 4),
        },
    }  # fmt: skip


def build_session(detections, start_unix, clock, width, height, cal, flights, step,
                  moved_at=None, shift_px=0.0):  # fmt: skip
    """Guvenilir kalibrasyonla izleri yeniden oynatir; ui/lib/oturum.ts bicimini dondurur.

    clock: ilk karenin yerel saati, "SS:DD:ss". step: ornekleme araligi, saniye.
    moved_at sonrasinda kimlik iddiasi yapilmaz.
    Kalibrasyon ayni kaydin ucuslarindan geldigi icin saglik "ok" yazilmaz: bu, kendi
    kendini dogrulamak olurdu.
    """
    engine, frames, events, adsb_time = Engine(cal, step), [], [], None
    shift_deg = round(float(np.degrees(shift_px / cal.p[3])), 3)
    for t, det in detections:
        near = _aircraft(flights, start_unix + t + cal.tau + LATENCY_S)
        if near:
            adsb_time = t
        moved = moved_at is not None and t >= moved_at
        health = ["shifted", shift_deg, 0] if moved else ["no_data", 0.0, 0]
        frame, new = engine.step(t, det, near, adsb_time, bool(near), health)
        frames.append(frame)
        events += new
    length = float(detections[-1][0]) if detections else 0.0
    return header(cal, width, height, clock, step, length / 3600) | {
        "sure": round(length, 2), "kare": frames, "olay": events,
    }  # fmt: skip
