"""gokgoz.live: canli hat, saglik, bellek siniri ve yalniz yerel ekran."""

import json
import urllib.error
import urllib.request

import numpy as np
import pytest
from test_field import T0, TAU, calibrated

from gokgoz.calibrate import load_calibration, save_calibration
from gokgoz.geo import Site
from gokgoz.live import KEEP_S, LivePipeline, is_camera, run, serve
from gokgoz.session import _aircraft

W, H = 3840, 2160
INFO = {"width": W, "height": H, "hours": 0.67}
GRAY = np.zeros((H, W), np.uint8)


class FakeTraffic:
    """Gercek yorungeleri veren ucus verisi; lost_at sonrasinda yanit gelmez."""

    max_age_s = 45.0

    def __init__(self, flights, lost_at=np.inf):
        self.flights, self.lost_at, self.received_t = flights, lost_at, None

    def tick(self, t):
        if t < self.lost_at:
            self.received_t = t

    def at(self, t):
        return _aircraft(self.flights, t)

    def trajectories(self):
        return self.flights


@pytest.fixture(scope="module")
def recording():
    return calibrated()


def play(recording, lost_at=np.inf, seconds=None, offset=0.0):
    flights, det, r = recording
    now = {}
    pipe = LivePipeline(r.calibration, INFO, lambda g: now["det"], Site(40.0, 33.0, 900.0))
    pipe.traffic = FakeTraffic(flights, T0 + lost_at)
    for t, d in det[:seconds]:
        now["det"] = d + np.array([offset, 0.0, 0.0])
        # Kayitta saat farki TAU; canlida kare gercek aninda damgalanir.
        pipe.traffic.tick(T0 + t + TAU)
        pipe.process(T0 + t + TAU, GRAY)
    return pipe


def test_live_names_aircraft_and_forgets_old_frames(recording):
    pipe = play(recording)
    data = json.loads(pipe.payload())
    names = {row[9] for k in data["kare"] for row in k["iz"] if row[8] == "known"}
    assert len(names) >= 3 and names <= {f"F{i}" for i in range(8)}
    assert data["kare"][0]["t"] == 0 and data["sure"] <= KEEP_S
    assert len(data["kare"]) <= KEEP_S + 1
    assert data["canli"]["taban"] > 0
    assert len(pipe.monitor.items) >= 1 and pipe.monitor.state.status != "shifted"
    assert not any(k in json.dumps(data) for k in ('"lat"', '"lon"'))


def test_lost_traffic_stops_unknown_claims(recording):
    pipe = play(recording, lost_at=100.0, seconds=600)
    late = [k for k in pipe.frames if k["t"] > 160]
    assert late and not any(k["adsb"] for k in late)
    assert not {row[8] for k in late for row in k["iz"]} & {"unknown", "known"}
    assert [e["durum"] for e in pipe.events if e["tur"] == "adsb"] == ["koptu"]


def test_clock_offset_of_the_recording_is_not_used(recording):
    pipe = LivePipeline(recording[2].calibration, INFO, None, Site(40.0, 33.0, 900.0))
    assert pipe.cal.tau == 0.0 and pipe.cal.cov[8, 8] == 0.25
    assert np.linalg.eigvalsh(pipe.cal.cov).min() >= -1e-12
    with pytest.raises(ValueError, match="kalibrasyon"):
        pipe.process(T0, np.zeros((10, 10), np.uint8))


def test_calibration_file_round_trip(recording, tmp_path):
    cal = recording[2].calibration
    save_calibration(cal, tmp_path / "k.json", W, H, 0.67)
    got, info = load_calibration(tmp_path / "k.json")
    assert np.array_equal(got.p, cal.p) and np.array_equal(got.cov, cal.cov)
    assert info == INFO and len(got.used) == len(cal.used) and got.tau == cal.tau


def get(port, host=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/oturum.json")
    if host:
        req.add_header("Host", host)
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()


def test_server_is_local_and_refuses_other_hosts(tmp_path):
    (tmp_path / "index.html").write_text("ekran", encoding="utf-8")
    server = serve(tmp_path, 0, b"{}")
    try:
        port = server.server_port
        assert server.server_address[0] == "127.0.0.1"
        assert get(port) == b"{}"
        server.payload = b'{"a":1}'
        assert get(port) == b'{"a":1}'
        with pytest.raises(urllib.error.HTTPError) as e:
            get(port, "kotu.example")
        assert e.value.code == 403
    finally:
        server.shutdown()
        server.server_close()


def test_run_skips_frames_instead_of_queueing(tmp_path):
    class Source:
        fps, n, closed = 200.0, 0, False

        def read(self):
            self.n += 1
            return np.full((4, 4), self.n % 250, np.uint8)

        def close(self):
            self.closed = True

    class Pipe:
        delay_s, seen = 0.0, 0

        def process(self, t, gray):
            self.seen += 1

        def payload(self):
            return b"{}"

    source, pipe = Source(), Pipe()
    run(source, pipe, lambda: None, 1.0, 0.1, tmp_path, 0, paced=True)
    assert 2 <= pipe.seen <= 11 < source.n
    assert source.closed


def test_camera_or_file():
    assert is_camera("0") and is_camera("rtsp://x/1") and not is_camera("a/b.mp4")
