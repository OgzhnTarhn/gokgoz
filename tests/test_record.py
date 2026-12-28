"""Tests for gokgoz.record: crash tolerant recorder, replay, ADS-B poller."""

import json
import zlib

import pytest

from gokgoz.record import AdsbPoller, Recorder, Replay, normalize_adsblol, replay


class FakeClock:
    def __init__(self, wall=1_700_000_000.0, mono=1000.0):
        self.wall, self.mono = wall, mono

    def advance(self, dt, drift=0.0):
        self.mono += dt
        self.wall += dt + drift

    def kwargs(self):
        return {"wall": lambda: self.wall, "mono": lambda: self.mono}


def test_round_trip_and_line_format(tmp_path):
    clock, config = FakeClock(), {"site": "istanbul", "note": "gök"}
    with Recorder(tmp_path, config, **clock.kwargs()) as rec:
        clock.advance(1.0)
        rec.write("frame", {"n": 1, "ok": True})
        clock.advance(1.0)
        rec.write("adsb", {"aircraft": [{"icao": "abc"}]})
    events = list(replay(tmp_path))
    assert events[0].kind == "session" and events[0].data["format"] == 1
    assert events[0].data["config"] == config
    assert [(e.kind, e.data) for e in events[1:3]] == [
        ("frame", {"n": 1, "ok": True}),
        ("adsb", {"aircraft": [{"icao": "abc"}]}),
    ]
    assert (events[1].t, events[1].mono) == pytest.approx((clock.wall - 1.0, clock.mono - 1.0))
    assert [(e.kind, e.t, e.mono, e.data) for e in replay(tmp_path)] == [
        (e.kind, e.t, e.mono, e.data) for e in events
    ]
    lines = (tmp_path / "seg-00000.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) >= 3
    for line in lines:
        text, crc = line.rsplit("\t", 1)
        assert len(crc) == 8 and int(crc, 16) == zlib.crc32(text.encode()) & 0xFFFFFFFF
        assert text == json.dumps(
            json.loads(text), separators=(",", ":"), sort_keys=True, ensure_ascii=False
        )


def test_truncated_and_flipped_lines_skipped(tmp_path):
    clock = FakeClock()
    with Recorder(tmp_path, {}, **clock.kwargs()) as rec:
        for i in range(4):
            clock.advance(1.0)
            rec.write("frame", {"i": i})
    seg = tmp_path / "seg-00000.jsonl"
    lines = seg.read_text(encoding="utf-8").splitlines()
    lines[2] = lines[2].replace('"i":1', '"i":9')  # valid JSON, wrong CRC
    seg.write_text("\n".join(lines) + "\n" + '{"k":"frame","t":1.0', encoding="utf-8")
    rep = Replay(tmp_path)
    events = list(rep)
    assert rep.bad == 2 and rep.good == len(events) and rep.good >= 4
    assert [e.data["i"] for e in events if e.kind == "frame"] == [0, 2, 3]


def test_rotation_keeps_order(tmp_path):
    clock = FakeClock()
    with Recorder(tmp_path, {}, max_bytes=400, **clock.kwargs()) as rec:
        for i in range(30):
            clock.advance(1.0)
            rec.write("frame", {"i": i, "pad": "x" * 20})
    segs = sorted(p.name for p in tmp_path.glob("seg-*.jsonl"))
    assert segs[:2] == ["seg-00000.jsonl", "seg-00001.jsonl"] and len(segs) >= 2
    assert [e.data["i"] for e in replay(tmp_path) if e.kind == "frame"] == list(range(30))


def test_clock_jump_event(tmp_path):
    clock = FakeClock()
    with Recorder(tmp_path, {}, **clock.kwargs()) as rec:
        rec.write("frame", {"i": 0})
        clock.advance(1.0, drift=0.1)  # drift changed by 0.1 s: no jump
        rec.write("frame", {"i": 1})
        clock.advance(1.0, drift=5.0)  # drift changed by 5 s: jump
        rec.write("frame", {"i": 2})
    assert [e.kind for e in replay(tmp_path)][:5] == [
        "session",
        "frame",
        "frame",
        "clock_jump",
        "frame",
    ]


@pytest.mark.parametrize("key", ["lat", "lon", "alt", "latitude", "longitude"])
def test_config_with_position_refused(tmp_path, key):
    with pytest.raises(ValueError):
        with Recorder(tmp_path, {"camera": {"site": {key: 41.0}}}):
            pass


def test_existing_directory_refused(tmp_path):
    clock = FakeClock()
    with Recorder(tmp_path, {}, **clock.kwargs()) as rec:
        rec.write("frame", {})
    with pytest.raises(FileExistsError):
        with Recorder(tmp_path, {}):
            pass


def test_poller_interval_and_backoff():
    clock, calls = FakeClock(), []

    def fetch():
        calls.append(1)
        if len(calls) <= 2:
            raise RuntimeError("boom")
        return {"ok": len(calls)}

    poller = AdsbPoller(fetch, daily_limit=100, min_interval=15.0, **clock.kwargs())
    assert "boom" in poller.poll()["error"] and len(calls) == 1
    clock.advance(14.0)
    assert poller.poll() is None
    clock.advance(1.0)
    assert "error" in poller.poll() and len(calls) == 2
    clock.advance(29.0)
    assert poller.poll() is None
    clock.advance(1.0)
    assert poller.poll() == {"ok": 3}
    clock.advance(14.0)
    assert poller.poll() is None
    clock.advance(1.0)
    assert poller.poll() == {"ok": 4}  # backoff reset on success


def test_poller_daily_limit_day_change_and_spread():
    day0 = 1_700_000_000.0 - 1_700_000_000.0 % 86400.0
    clock = FakeClock(wall=day0 + 10.0, mono=100.0)
    poller = AdsbPoller(lambda: {"ok": True}, daily_limit=3, min_interval=1.0, **clock.kwargs())
    assert poller.budget_left == 3
    for _ in range(3):
        clock.advance(1.0)
        assert poller.poll() == {"ok": True}
    assert poller.budget_left == 0
    clock.advance(1.0)
    assert poller.poll() is None
    clock.advance(86400.0)
    assert poller.budget_left == 3 and poller.poll() == {"ok": True}
    assert poller.budget_left == 2
    clock = FakeClock(wall=day0 + 43200.0, mono=100.0)
    spread = AdsbPoller(
        lambda: {"ok": True}, daily_limit=4, min_interval=15.0, spread=True, **clock.kwargs()
    )
    assert spread.poll() == {"ok": True}
    clock.advance(10799.0)  # 43200 s left / 4 budget = 10800 s
    assert spread.poll() is None
    clock.advance(1.0)
    assert spread.poll() == {"ok": True}


def test_normalize_adsblol():
    payload = {
        "now": 1_700_000_000_000,
        "aircraft": [
            {
                "hex": "abc123",
                "category": "A3",
                "lat": 40.0,
                "lon": 29.0,
                "alt_geom": 10000,
                "gs": 200.0,
                "track": 90.0,
                "baro_rate": -600.0,
                "nac_p": 9,
                "seen_pos": 2.5,
            },
            {"hex": "def456", "lat": 41.0, "lon": 30.0, "alt_baro": 5000, "seen_pos": 1.0},
            {
                "hex": "aaa111",
                "lat": 42.0,
                "lon": 31.0,
                "alt_geom": None,
                "alt_baro": 3000,
                "seen_pos": 0.5,
            },
        ],
    }
    a, b, c = normalize_adsblol(payload, received_t=1_700_000_000.0)
    assert a["category"] == "A3" and b["category"] is None
    assert a["icao"] == "abc123" and a["t"] == pytest.approx(1_700_000_000.0 - 2.5)
    assert (a["lat"], a["lon"]) == (40.0, 29.0)
    assert a["h"] == pytest.approx(10000 * 0.3048) and a["baro_only"] is False
    assert a["gs_mps"] == pytest.approx(200 * 0.514444, rel=1e-3)
    assert a["vrate_mps"] == pytest.approx(-600 * 0.3048 / 60.0, rel=1e-3)
    assert set(a) == {
        "icao",
        "t",
        "lat",
        "lon",
        "h",
        "baro_only",
        "gs_mps",
        "track_deg",
        "vrate_mps",
        "nac_p",
        "nic",
        "category",
    }
    assert b["baro_only"] is True and b["h"] == pytest.approx(5000 * 0.3048)
    assert c["baro_only"] is True and c["h"] == pytest.approx(3000 * 0.3048)
    payload = {
        "now": 1_700_000_000.0,
        "aircraft": [
            {"hex": "ok1", "lat": 40.0, "lon": 29.0, "alt_baro": 1000, "seen_pos": 15.0},
            {"hex": "gnd", "lat": 40.0, "lon": 29.0, "alt_baro": "ground", "seen_pos": 1.0},
            {"hex": "nopos", "alt_baro": 1000, "seen_pos": 1.0},
            {"hex": "old", "lat": 40.0, "lon": 29.0, "alt_baro": 1000, "seen_pos": 15.5},
            {"hex": "bad", "lat": "nope", "lon": 29.0, "alt_baro": 1000, "seen_pos": 1.0},
            None,
            {"hex": "ok2", "lat": 41.0, "lon": 30.0, "alt_baro": 2000, "seen_pos": 0.0},
        ],
    }
    out = normalize_adsblol(payload, received_t=1_700_000_000.0)
    assert [a["icao"] for a in out] == ["ok1", "ok2"]
    assert [a["t"] for a in out] == pytest.approx([1_700_000_000.0 - 15.0, 1_700_000_000.0])


def test_normalize_live_adsblol_shape():
    # Canli API yanitinin bicimi (deger ve kimlik uydurma)
    row = {
        "hex": "780000",
        "type": "adsb_icao",
        "alt_baro": 37000,
        "alt_geom": 36800,
        "gs": 505.9,
        "track": 123.5,
        "baro_rate": 0,
        "category": "A5",
        "lat": 40.0,
        "lon": 32.0,
        "nic": 8,
        "nac_p": 9,
        "seen_pos": 0.767,
    }
    out = normalize_adsblol({"ac": [row], "msg": "No error", "now": 1_700_000_000_000}, 0.0)
    assert len(out) == 1 and out[0]["category"] == "A5"
    assert out[0]["t"] == pytest.approx(1_700_000_000.0 - 0.767)
    assert out[0]["h"] == pytest.approx(36800 * 0.3048)
