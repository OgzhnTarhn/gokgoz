"""gokgoz.traffic: 15 saniyede bir gelen ucus verisiyle kimlik kararli kalmali."""

from types import SimpleNamespace

import numpy as np
import pytest

from gokgoz.geo import Site, apparent_direction, enu_to_azel, geodetic_to_enu
from gokgoz.identify import Identifier
from gokgoz.traffic import MAX_AGE_S, LiveTraffic

SITE = Site(40.0, 33.0, 900.0)
LON_RATE = 0.0026  # derece/sn, yaklasik 220 m/s doguya


def truth(t):
    """Doguya duz ucan ucagin ENU konumu."""
    return np.asarray(geodetic_to_enu([40.2], [32.95 + LON_RATE * t], [10000.0], SITE))[0]


SPEED = float(np.linalg.norm(truth(1.0) - truth(0.0)))


def row(t, icao="abc123", **kw):
    base = {
        "icao": icao, "t": t, "lat": 40.2, "lon": 32.95 + LON_RATE * t, "h": 10000.0,
        "baro_only": False, "gs_mps": SPEED, "track_deg": 90.0, "vrate_mps": 0.0, "nac_p": 9,
    }  # fmt: skip
    return base | kw


def track(t):
    az, el, _ = enu_to_azel(apparent_direction(np.stack([truth(t), truth(t + 1)])))
    x = np.array([az[0], el[0], az[1] - az[0], el[1] - el[0]])
    return SimpleNamespace(id=1, x=x, P=np.diag([1e-8, 1e-8, 1e-10, 1e-10]))


def test_position_is_carried_forward():
    tr = LiveTraffic(SITE)
    tr.add([row(0.0)], 1.0)
    a = tr.at(15.0)[0]
    assert np.linalg.norm(truth(15.0) - truth(0.0)) > 3000
    assert np.linalg.norm(a["enu"] - truth(15.0)) < 20
    assert a["age_s"] == 15.0


def test_uncertainty_grows_with_age_until_dropped():
    tr = LiveTraffic(SITE)
    tr.add([row(0.0)], 1.0)
    s = [tr.at(t)[0]["sigma_m"] for t in (0.0, 5.0, 15.0, 30.0)]
    assert s == sorted(s) and s[0] == pytest.approx(30.0) and s[-1] > 10 * s[0]
    assert tr.at(MAX_AGE_S + 1) == []


def test_slow_polling_keeps_a_known_aircraft_known():
    """Eski davranis: ham konum ve 10 sn siniri. Ayni veriyle kimlik surekli kaybolurdu."""
    tr, old = LiveTraffic(SITE), Identifier()
    new = tr.identifier()
    seen, before, raw, got = [], [], [], None
    for t in np.arange(0.0, 90.0):
        if t % 15 == 0:
            raw, got = [{"icao": "abc123", "enu": truth(t - 4.0), "sigma_m": 30.0}], t
            tr.add([row(t - 4.0)], t)
        seen.append(new.update(t, [track(t)], tr.at(t), tr.received_t)[1].status)
        before.append(old.update(t, [track(t)], raw, got)[1].status)
    assert set(seen[4:]) == {"known"}
    assert "no_adsb" in before[4:] and "unknown" in before[4:]


def test_lost_feed_is_reported_as_missing_data():
    tr = LiveTraffic(SITE)
    ident = tr.identifier()
    tr.add([row(0.0)], 0.0)
    status = {t: ident.update(t, [track(t)], tr.at(t), tr.received_t)[1].status
              for t in np.arange(0.0, 60.0)}  # fmt: skip
    assert status[30.0] == "known"
    assert status[50.0] == "no_adsb"


def test_known_aircraft_that_leaves_the_feed_is_not_unknown():
    """Veri akisi surerken tek ucagin konumu eskirse iddia geri cekilir, alarm verilmez."""
    tr = LiveTraffic(SITE)
    ident = tr.identifier()
    tr.add([row(0.0)], 0.0)
    status = {}
    for t in np.arange(0.0, 90.0):
        if t and t % 15 == 0:
            tr.add([row(t, "def456", lat=41.0)], t)  # baska ucak; akis canli
        status[t] = ident.update(t, [track(t)], tr.at(t), tr.received_t)[1].status
    assert status[40.0] == "known"
    assert {status[t] for t in np.arange(47.0, 90.0)} == {"no_adsb"}


def test_turning_aircraft_gets_more_room():
    straight, turning = LiveTraffic(SITE), LiveTraffic(SITE)
    for tr in (straight, turning):
        tr.add([row(0.0)], 0.0)
    straight.add([row(15.0)], 15.0)
    turning.add([row(15.0, track_deg=130.0)], 15.0)
    assert turning.at(30.0)[0]["sigma_m"] > 3 * straight.at(30.0)[0]["sigma_m"]


def test_missing_speed_is_estimated_or_admitted():
    tr = LiveTraffic(SITE)
    blind = {"gs_mps": np.nan, "track_deg": np.nan, "vrate_mps": np.nan}
    tr.add([row(0.0, **blind)], 0.0)
    assert tr.at(10.0)[0]["sigma_m"] > 2000
    tr.add([row(15.0, **blind)], 15.0)
    a = tr.at(25.0)[0]
    assert np.linalg.norm(a["enu"] - truth(25.0)) < 50 and a["sigma_m"] < 200


def test_old_report_is_ignored_and_gone_aircraft_forgotten():
    tr = LiveTraffic(SITE)
    tr.add([row(10.0)], 10.0)
    tr.add([row(5.0, lat=41.0)], 12.0)
    assert np.linalg.norm(tr.at(10.0)[0]["enu"] - truth(10.0)) < 1
    tr.add([], 100.0)
    assert not tr._last and tr.received_t == 100.0
