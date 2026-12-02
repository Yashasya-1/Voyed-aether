"""ENV-001 tests on SIMULATED series (synthetic seasonal climate with injected events).
These test software behaviour, not scientific skill — see docs/phase2/PHASE_2_SCIENTIFIC_VALIDATION.md."""
import math
from datetime import date, timedelta

import numpy as np
import pytest
from aether_engines.atmospheric import env001, stats, validation

LOC = {"latitude": 28.6, "longitude": 77.2, "name": "SIMULATED test point"}
rng = np.random.default_rng(42)


def seasonal(start: date, end: date, mean=30.0, amp=8.0, noise=1.5):
    out, d = [], start
    while d <= end:
        doy = d.timetuple().tm_yday
        out.append((d, float(mean + amp * math.sin(2 * math.pi * (doy - 100) / 365.25) + rng.normal(0, noise))))
        d += timedelta(days=1)
    return out


HIST = seasonal(date(1991, 1, 1), date(2020, 12, 31))


def test_describe_counts_missing():
    d = stats.describe([1.0, None, 3.0, None])
    assert d["n_missing"] == 2 and d["missing_pct"] == 50.0 and d["mean"] == 2.0


def test_trend_detects_slope():
    years = [date(y, 7, 1) for y in range(1990, 2021)]
    vals = [10 + 0.03 * (y.year - 1990) for y in years]
    t = stats.trend(years, vals)
    assert t["slope_per_decade"] == pytest.approx(0.3, abs=0.01) and t["significant_at_0.05"]
    assert stats.trend(years[:5], vals[:5])["status"] == "insufficient_data"


def test_seasonal_reference_accounts_for_season():
    summer = stats.seasonal_reference(HIST, date(2024, 6, 1), 7)
    winter = stats.seasonal_reference(HIST, date(2024, 1, 1), 7)
    assert summer.mean() - winter.mean() > 8  # season matters; a single annual threshold would be wrong
    assert summer.size == pytest.approx(30 * 15, abs=30)


def test_injected_heatwave_detected_and_noise_not():
    analysis = seasonal(date(2024, 5, 1), date(2024, 5, 31))
    analysis = [(d, v + 9.0) if date(2024, 5, 20) <= d <= date(2024, 5, 25) else (d, v) for d, v in analysis]
    ev = env001.detect_extreme_heat(analysis, HIST, LOC, ["SIMULATED"], india_plains=True)
    heat = [e for e in ev if e["event_type"] == "extreme_heat"]
    assert len(heat) == 1
    assert heat[0]["observation_period"] == {"start": "2024-05-20", "end": "2024-05-25"}
    assert "confidence" not in str(heat[0]).lower()
    assert heat[0]["supporting_measurements"]["imd_plains_criterion_days"]


def test_abstains_without_reference():
    short_hist = seasonal(date(2019, 1, 1), date(2020, 12, 31))
    ev = env001.detect_extreme_heat(seasonal(date(2024, 5, 1), date(2024, 5, 10)), short_hist, LOC, ["SIMULATED"])
    assert ev[0]["status"] == "insufficient_reference"


def test_imd_rain_categories():
    series = [(date(2024, 7, 1), 70.0), (date(2024, 7, 2), 120.0), (date(2024, 7, 3), 210.0), (date(2024, 7, 4), 10.0)]
    ev = env001.detect_heavy_precipitation(series, [], LOC, ["SIMULATED"])
    assert [e["level"] for e in ev] == ["heavy", "very heavy", "extremely heavy"]


def test_missing_values_not_imputed():
    series = [(date(2024, 7, 1), None), (date(2024, 7, 2), 250.0)]
    ev = env001.detect_heavy_precipitation(series, [], LOC, ["SIMULATED"])
    assert len(ev) == 1 and ev[0]["data_quality"]["analysis_missing_pct"] == 50.0


def test_strong_wind_beaufort():
    ev = env001.detect_strong_wind([(date(2024, 1, 1), 18.0), (date(2024, 1, 2), 5.0)], [], LOC, ["SIMULATED"])
    assert ev[0]["level"].startswith("gale")


def test_pressure_anomaly_seasonal():
    hist = seasonal(date(1991, 1, 1), date(2020, 12, 31), mean=1005, amp=6, noise=2)
    analysis = [(date(2024, 6, 10), 985.0), (date(2024, 6, 11), 1010.0)]  # seasonal normal ≈1010 hPa
    ev = env001.detect_abnormal_pressure(analysis, hist, LOC, ["SIMULATED"])
    assert len(ev) == 1 and ev[0]["level"] == "low"


def test_full_analysis_structure():
    res = env001.analyse(LOC, {"air_temperature_2m_max": seasonal(date(2024, 5, 1), date(2024, 5, 31))},
                         {"air_temperature_2m_max": HIST}, ["SIMULATED"])
    assert res["engine"] == "AETHER-ENV-001" and "statistics" in res and res["trends"]["air_temperature_2m_max"]["years_used"] == 30


def test_method_comparison_runs_and_reports_metrics():
    analysis = seasonal(date(2024, 1, 1), date(2024, 12, 31))
    truth = {date(2024, 5, d) for d in range(20, 28)}
    analysis = [(d, v + 9.0) if d in truth else (d, v) for d, v in analysis]
    res = validation.compare_methods(analysis, HIST, truth, fixed_threshold=40.0)
    assert res["status"] == "ok"
    m = res["methods"]
    assert m["seasonal_percentile"]["recall"] == 1.0
    assert set(m) == {"baseline_fixed_threshold", "seasonal_percentile", "robust_z_mad", "isolation_forest"}


def test_method_comparison_refuses_tiny_label_sets():
    assert validation.compare_methods(HIST[:10], HIST, {HIST[0][0]}, 40)["status"] == "insufficient_labels"
