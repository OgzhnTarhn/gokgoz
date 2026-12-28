"""Cokme dayanikli, eklemeli oturum kaydedici, birebir oynatma ve ADS-B yoklayici."""

from __future__ import annotations

import json
import math
import time
import zlib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

FORMAT_VERSION = 1
SEGMENT_GLOB = "seg-*.jsonl"
POSITION_KEYS = frozenset({"lat", "lon", "alt", "latitude", "longitude"})
CLOCK_JUMP_S = 0.25
MAX_BACKOFF_S = 600.0
DAY_S = 86400.0
FT_TO_M = 0.3048
KT_TO_MPS = 0.514444
FPM_TO_MPS = 0.3048 / 60.0
MAX_SEEN_POS_S = 15.0


@dataclass(frozen=True)
class Event:
    """Oynatilan tek bir olay: tur, duvar zamani, monoton zaman, veri."""

    kind: str
    t: float
    mono: float
    data: dict[str, Any]


def _find_position_key(obj: Any, path: str = "") -> str | None:
    """Yapinin herhangi bir derinliginde kamera konumu anahtari arar."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            name = str(key)
            here = f"{path}.{name}" if path else name
            if isinstance(key, str) and key.lower() in POSITION_KEYS:
                return here
            found = _find_position_key(value, here)
            if found is not None:
                return found
    elif isinstance(obj, (list, tuple)):
        for i, value in enumerate(obj):
            found = _find_position_key(value, f"{path}[{i}]")
            if found is not None:
                return found
    return None


class Recorder:
    """Her satiri hemen diske yazan, boyut asiminda segment degistiren kaydedici."""

    def __init__(
        self,
        directory: str | Path,
        config: dict[str, Any],
        wall: Callable[[], float] = time.time,
        mono: Callable[[], float] = time.monotonic,
        max_bytes: int = 64 * 1024 * 1024,
    ):
        self.directory = Path(directory)
        self.config = config
        self.wall, self.mono, self.max_bytes = wall, mono, max_bytes
        bad = _find_position_key(config)
        if bad is not None:
            raise ValueError(f"config kamera konumu iceremez: {bad}")
        if any(self.directory.glob(SEGMENT_GLOB)):
            raise FileExistsError(f"dizinde zaten segment var: {self.directory}")
        self._fh: Any = None
        self._index = 0
        self._size = 0
        self._drift: float | None = None
        self._count = 0

    def __enter__(self) -> Recorder:
        self.directory.mkdir(parents=True, exist_ok=True)
        self._emit("session", {"format": FORMAT_VERSION, "config": self.config})
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._fh is None:
            return None
        try:
            self._emit("end", {"events": self._count, "error": None if exc is None else str(exc)})
        except OSError:
            pass
        finally:
            self._fh.close()
            self._fh = None
        return None

    def write(self, kind: str, payload: dict[str, Any]) -> None:
        """Bir olayi yazar; saat kaymasi varsa once clock_jump olayi ekler."""
        if self._fh is None:
            raise RuntimeError("kaydedici acik degil")
        now_wall, now_mono = self.wall(), self.mono()
        drift = now_wall - now_mono
        if self._drift is not None and abs(drift - self._drift) > CLOCK_JUMP_S:
            self._emit(
                "clock_jump",
                {"drift": drift, "delta": drift - self._drift},
                now_wall,
                now_mono,
            )
        self._emit(kind, payload, now_wall, now_mono)

    def _emit(
        self,
        kind: str,
        payload: dict[str, Any],
        t: float | None = None,
        m: float | None = None,
    ) -> None:
        """Olayi JSON satiri + CRC32 olarak yazar ve tamponu bosaltir."""
        if t is None or m is None:
            t, m = self.wall(), self.mono()
        self._drift = t - m
        event = {"k": kind, "t": float(t), "m": float(m), "d": payload}
        text = json.dumps(event, separators=(",", ":"), sort_keys=True, ensure_ascii=False)
        crc = zlib.crc32(text.encode("utf-8")) & 0xFFFFFFFF
        self._write_line(f"{text}\t{crc:08x}\n".encode())
        self._count += 1

    def _write_line(self, line: bytes) -> None:
        """Satiri yazar; boyut asilacaksa once yeni segmente gecer."""
        if self._fh is None or (self._size > 0 and self._size + len(line) > self.max_bytes):
            self._open_segment()
        self._fh.write(line)
        self._fh.flush()
        self._size += len(line)

    def _open_segment(self) -> None:
        """Siradaki seg-NNNNN.jsonl dosyasini acar."""
        if self._fh is not None:
            self._fh.close()
        path = self.directory / f"seg-{self._index:05d}.jsonl"
        self._fh = path.open("ab")
        self._size = path.stat().st_size
        self._index += 1


class Replay:
    """Segmentleri sirayla okur; bozuk veya kesik satirlari atlayip sayar."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.good = 0
        self.bad = 0

    def __iter__(self) -> Iterator[Event]:
        self.good = self.bad = 0
        for path in sorted(self.directory.glob(SEGMENT_GLOB)):
            with path.open("rb") as fh:
                for raw in fh:
                    event = _parse_line(raw)
                    if event is None:
                        self.bad += 1
                    else:
                        self.good += 1
                        yield event


def _parse_line(raw: bytes) -> Event | None:
    """Tek satiri CRC ve alanlarini dogrulayarak Event'e cevirir; bozuksa None."""
    try:
        text, crc = raw.rstrip(b"\r\n").rsplit(b"\t", 1)
        if len(crc) != 8 or int(crc, 16) != zlib.crc32(text) & 0xFFFFFFFF:
            return None
        obj = json.loads(text.decode("utf-8"))
        return Event(str(obj["k"]), float(obj["t"]), float(obj["m"]), obj["d"])
    except (ValueError, KeyError, TypeError, UnicodeDecodeError):
        return None


def replay(directory: str | Path) -> Iterator[Event]:
    """Dizindeki tum olaylari dosya sirasinda dondurur."""
    return iter(Replay(directory))


class AdsbPoller:
    """Gunluk butce ve asgari aralikla ADS-B kaynagini yoklar; hatada ustel geri cekilir."""

    def __init__(
        self,
        fetch: Callable[[], dict[str, Any]],
        daily_limit: int = 500,
        min_interval: float = 15.0,
        wall: Callable[[], float] = time.time,
        mono: Callable[[], float] = time.monotonic,
        spread: bool = False,
    ):
        self.fetch, self.daily_limit, self.min_interval = fetch, daily_limit, min_interval
        self.wall, self.mono, self.spread = wall, mono, spread
        self._day: int | None = None
        self._used = 0
        self._last_mono: float | None = None
        self._failures = 0

    def _roll_day(self, now: float) -> None:
        """UTC gunu degistiyse butceyi sifirlar."""
        day = int(now // DAY_S)
        if day != self._day:
            self._day, self._used = day, 0

    @property
    def budget_left(self) -> int:
        """Bugun kalan cagri hakki."""
        self._roll_day(self.wall())
        return max(0, self.daily_limit - self._used)

    def _interval(self, now: float) -> float:
        """Etkin bekleme suresi; spread acikken gunun kalanina yayilir."""
        wait = min(MAX_BACKOFF_S, self.min_interval * 2.0 ** max(0, self._failures - 1))
        if not self.spread:
            return wait
        left = max(0, self.daily_limit - self._used)
        if left <= 0:
            return wait
        day_end = (int(now // DAY_S) + 1) * DAY_S
        return max(wait, (day_end - now) / left)

    def poll(self) -> dict[str, Any] | None:
        """Zamani geldiyse fetch eder; hata dondurur, sirasi gelmediyse None."""
        now_wall, now_mono = self.wall(), self.mono()
        self._roll_day(now_wall)
        if self._used >= self.daily_limit:
            return None
        if self._last_mono is not None and now_mono - self._last_mono < self._interval(now_wall):
            return None
        self._used += 1
        self._last_mono = now_mono
        try:
            out = self.fetch()
        except Exception as exc:  # noqa: BLE001 - her hata geri cekilmeye yol acar
            self._failures += 1
            return {"error": f"{type(exc).__name__}: {exc}"}
        self._failures = 0
        return out


def _num(value: Any) -> float | None:
    """Sonlu sayi dondurur; gecersizse None."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def _int_or_none(value: Any) -> int | None:
    """Tam sayi dondurur; gecersizse None."""
    num = _num(value)
    return None if num is None else int(num)


def normalize_adsblol(payload: dict[str, Any], received_t: float) -> list[dict[str, Any]]:
    """adsb.lol yanitini vektorize edilmis ucak sozluklerine cevirir."""
    # adsb.lol "ac", yerel readsb alicisi "aircraft" anahtarini kullanir.
    aircraft = None
    if isinstance(payload, dict):
        aircraft = payload.get("ac", payload.get("aircraft"))
    if not isinstance(aircraft, list):
        return []
    now = _num(payload.get("now"))
    if now is None:
        now = float(received_t)
    elif now > 1e11:
        now /= 1000.0
    rows = [a for a in aircraft if isinstance(a, dict)]
    if not rows:
        return []
    icao = np.array([str(a.get("hex", "")) for a in rows], dtype=object)
    lat = np.array([np.nan if (v := _num(a.get("lat"))) is None else v for a in rows])
    lon = np.array([np.nan if (v := _num(a.get("lon"))) is None else v for a in rows])
    seen = np.array([np.nan if (v := _num(a.get("seen_pos"))) is None else v for a in rows])
    geom = np.array([np.nan if (v := _num(a.get("alt_geom"))) is None else v for a in rows])
    baro = np.array([np.nan if (v := _num(a.get("alt_baro"))) is None else v for a in rows])
    gs = np.array([np.nan if (v := _num(a.get("gs"))) is None else v for a in rows])
    track = np.array([np.nan if (v := _num(a.get("track"))) is None else v for a in rows])
    vrate = np.array([np.nan if (v := _num(a.get("baro_rate"))) is None else v for a in rows])
    nac_p = np.array([np.nan if (v := _num(a.get("nac_p"))) is None else v for a in rows])
    nic = np.array([np.nan if (v := _num(a.get("nic"))) is None else v for a in rows])
    baro_only = np.isnan(geom) & ~np.isnan(baro)
    h = np.where(np.isnan(geom), baro, geom) * FT_TO_M
    keep = (
        (icao != "")
        & np.isfinite(lat)
        & np.isfinite(lon)
        & np.isfinite(seen)
        & (seen <= MAX_SEEN_POS_S)
        & np.isfinite(h)
    )
    t = now - seen
    return [
        {
            "icao": str(icao[i]),
            "t": float(t[i]),
            "lat": float(lat[i]),
            "lon": float(lon[i]),
            "h": float(h[i]),
            "baro_only": bool(baro_only[i]),
            "gs_mps": float(gs[i] * KT_TO_MPS),
            "track_deg": float(track[i]),
            "vrate_mps": float(vrate[i] * FPM_TO_MPS),
            "nac_p": _int_or_none(nac_p[i]),
            "nic": _int_or_none(nic[i]),
            "category": rows[i].get("category"),
        }
        for i in np.flatnonzero(keep)
    ]
