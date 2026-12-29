import json
import time

import numpy as np
import pytest

from gokgoz import cli
from gokgoz.record import AdsbPoller, replay


class FlakySource:
    """Ucuncu ve dorduncu okumada kopan kaynak."""

    fps = 1000.0

    def __init__(self):
        self.n = 0

    def read(self):
        self.n += 1
        return None if self.n in (3, 4) else np.full((4, 6), self.n, np.uint8)

    def close(self):
        pass


def fake_time():
    now = [0.0]

    def sleep(dt):
        now[0] += max(dt, 1e-3)

    return (lambda: now[0]), sleep


def test_record_survives_source_loss_and_adsb_errors(tmp_path):
    replies = iter([OSError("koptu"), {"now": 1e9, "aircraft": []}])

    def fetch():
        r = next(replies)
        if isinstance(r, Exception):
            raise r
        return r

    clock, sleep = fake_time()
    poller = AdsbPoller(fetch, min_interval=0.001, daily_limit=2, mono=clock)
    cli.record(FlakySource(), poller, tmp_path / "k", 0.0085, True, clock, sleep)
    events = list(replay(tmp_path / "k"))
    kinds = [e.kind for e in events]
    assert kinds[0] == "session" and kinds[-1] == "end"
    assert [e.data["connected"] for e in events if e.kind == "source"] == [True, False, True]
    assert kinds.count("adsb_error") == 1 and kinds.count("adsb") == 1
    frames = [e for e in events if e.kind == "frame"]
    assert len(frames) >= 5
    assert all((tmp_path / "k" / e.data["file"]).exists() for e in frames)


def test_summary_is_repeatable(tmp_path):
    clock, sleep = fake_time()
    cli.record(cli.SyntheticSource(fps=100.0), None, tmp_path / "k", 0.2, False, clock, sleep)
    a, b = cli.summary(tmp_path / "k"), cli.summary(tmp_path / "k")
    assert a == b and a["bad_lines"] == 0 and a["events"]["frame"] >= 20


def test_fetch_error_does_not_leak_position(monkeypatch):
    def fail(req, timeout):
        raise OSError(f"baglanamadi {req.full_url}")

    monkeypatch.setattr(cli.urllib.request, "urlopen", fail)
    with pytest.raises(RuntimeError) as e:
        cli.adsb_fetcher(12.34, 56.78)()
    assert "12.3" not in str(e.value) and e.value.__cause__ is None


def test_command_line(tmp_path, capsys):
    args = ["kaydet", str(tmp_path / "k"), "--sure", "0.1", "--fps", "50"]
    cli.main(args)
    assert json.loads(capsys.readouterr().out)["events"]["frame"] >= 3


def test_poll_interval_stays_usable_for_calibration():
    assert cli.poll_interval(3600) == 15.0
    assert cli.poll_interval(3 * 3600) == 24.0  # MAX_GAP 45 sn altinda


def test_slow_adsb_does_not_stall_frames(tmp_path):
    def fetch():
        time.sleep(0.5)
        return {"now": 0, "ac": []}

    poller = AdsbPoller(fetch, min_interval=0.01)
    cli.record(cli.SyntheticSource(fps=20.0), poller, tmp_path / "k", 1.5)
    s = cli.summary(tmp_path / "k")
    assert s["events"]["adsb"] >= 2
    assert s["longest_frame_gap_s"] < 0.3
