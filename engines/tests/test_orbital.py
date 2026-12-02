"""SGP4 engine tests.

FIXTURE NOTE: the element set below is a hand-written test fixture with
ISS-like elements; it is not a real published element set.
"""
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from aether_engines.orbital_mechanics import (
    element_age_days,
    ground_track,
    objects_from_omm,
    propagate,
)
from sgp4.api import jday

FIXTURE = {
    "OBJECT_NAME": "TEST-ISS-LIKE", "OBJECT_ID": "1998-067A", "EPOCH": "2024-01-01T12:00:00.000000",
    "MEAN_MOTION": 15.5, "ECCENTRICITY": 0.0006703, "INCLINATION": 51.6416, "RA_OF_ASC_NODE": 247.4627,
    "ARG_OF_PERICENTER": 130.536, "MEAN_ANOMALY": 325.0288, "EPHEMERIS_TYPE": 0, "CLASSIFICATION_TYPE": "U",
    "NORAD_CAT_ID": 25544, "ELEMENT_SET_NO": 999, "REV_AT_EPOCH": 12345, "BSTAR": 0.00030306,
    "MEAN_MOTION_DOT": 0.00016717, "MEAN_MOTION_DDOT": 0,
}
EPOCH = datetime(2024, 1, 1, 12, tzinfo=UTC)


def _obj():
    objs, errs = objects_from_omm([FIXTURE])
    assert not errs
    return objs[0]


def test_physically_plausible_leo_state():
    s = propagate(_obj(), [EPOCH + timedelta(minutes=10)])[0]
    # Mean motion 15.5 rev/day ⇒ a ≈ 6796 km ⇒ altitude ≈ 400–440 km (WGS84 ellipsoid varies with latitude)
    assert 390 < s.altitude_km < 445
    assert 7.5 < s.speed_km_s < 7.8
    assert abs(s.latitude_deg) <= 51.7  # cannot exceed inclination
    assert -180 <= s.longitude_deg <= 180


def test_skyfield_matches_direct_sgp4_radius():
    obj = _obj()
    t = EPOCH + timedelta(hours=3)
    jd, fr = jday(t.year, t.month, t.day, t.hour, t.minute, t.second)
    e, r_teme, _ = obj.satrec.sgp4(jd, fr)
    assert e == 0
    from skyfield.api import EarthSatellite, load
    ts = load.timescale(builtin=True)
    r_sky = EarthSatellite.from_satrec(obj.satrec, ts).at(ts.from_datetime(t)).position.km
    # Frames differ (TEME vs GCRS) by a rotation, so radii must agree to < 1 m.
    assert abs(np.linalg.norm(r_teme) - np.linalg.norm(r_sky)) < 1e-3


def test_ground_track_period():
    track = ground_track(_obj(), EPOCH, minutes=93, step_s=60)
    assert len(track) == 94
    # After ~one orbital period (1440/15.5 ≈ 92.9 min) latitude returns close to start.
    assert abs(track[0].latitude_deg - track[-1].latitude_deg) < 3.0


def test_element_age():
    assert element_age_days(_obj(), EPOCH + timedelta(days=2)) == pytest.approx(2.0)


def test_bad_record_reported_not_fabricated():
    objs, errs = objects_from_omm([{"OBJECT_NAME": "BROKEN"}])
    assert objs == [] and len(errs) == 1


def test_ground_track_validates_inputs():
    with pytest.raises(ValueError):
        ground_track(_obj(), EPOCH, minutes=0, step_s=60)


def test_epoch_without_fraction_accepted():
    objs, errs = objects_from_omm([{**FIXTURE, "EPOCH": "2024-01-01T12:00:00"}])
    assert not errs and objs[0].epoch == EPOCH


def test_vallado_reference_case_00005():
    """Published SGP4 verification case (Vallado, Crawford, Hujsak & Kelso 2006, AIAA 2006-6753), satellite 00005 at
    tsince = 0: r = (7022.46529266, -1400.08296755, 0.03995155) km, v = (1.893841015, 6.405893759, 4.534807250) km/s (TEME)."""
    from sgp4.api import Satrec
    l1 = "1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753"
    l2 = "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667"
    s = Satrec.twoline2rv(l1, l2)
    e, r, v = s.sgp4_tsince(0.0)
    assert e == 0
    assert np.allclose(r, (7022.46529266, -1400.08296755, 0.03995155), atol=1e-6)
    assert np.allclose(v, (1.893841015, 6.405893759, 4.534807250), atol=1e-8)


def test_orbital_parameters_plausible():
    from aether_engines.orbital_mechanics.propagation import orbital_parameters
    p = orbital_parameters(_obj())
    assert p["period_min"] == pytest.approx(1440 / 15.5, rel=2e-3)
    assert 380 < p["perigee_altitude_km"] < p["apogee_altitude_km"] < 450
    assert p["regime"] == "LEO" and "TEME" in p["frame_note"]
