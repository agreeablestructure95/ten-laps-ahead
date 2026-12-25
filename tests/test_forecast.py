import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
import numpy as np, pandas as pd
import forecast, stint_data

def laps(seed=0, n=40, stop=20):
    """Four cars, one tyre change each, and a steady 0.05 s a lap of tyre wear."""
    rng, rows = np.random.default_rng(seed), []
    for car in range(1, 5):
        for lap in range(1, n + 1):
            stint = 1 + (lap > stop); age = lap - 1 if stint == 1 else lap - stop - 1
            rows.append(dict(race=1, year=2024, circuit=5, driver_number=car, stint_number=stint, lap_number=lap, laps=n, compound="MEDIUM" if stint == 1 else "HARD", age=age,
                             lap_duration=90 + 0.05 * age + rng.normal(0, 0.02), track_temperature=30.0, clean=lap not in (1, stop, stop + 1), usable=lap not in (1, stop, stop + 1)))
    return pd.DataFrame(rows)

def test_a_forecast_uses_nothing_that_came_later():
    d = laps(); hist = forecast.history(d.assign(year=2023)); at = 12
    changed = d.copy(); later = changed.lap_number > at
    changed.loc[later, "lap_duration"] += 5; changed.loc[later, "track_temperature"] = 50.0
    pick = lambda e: e[e.lap <= at][forecast.X].reset_index(drop=True)
    a, b = (pick(forecast.examples(x, hist, every=True)) for x in (d, changed))
    assert len(a) > 50; pd.testing.assert_frame_equal(a, b)

def test_scoring_never_crosses_a_tyre_change():
    d = laps(); e = forecast.examples(d, forecast.history(d.assign(year=2023)))
    assert (e.age_then == e.age + e.k).all() and not ((e.lap <= 20) & (e.lap + e.k > 20)).any() and e.actual.notna().all()

def test_the_page_gets_all_ten_laps_but_none_after_the_flag():
    d = laps(); e = forecast.examples(d, forecast.history(d.assign(year=2023)), every=True)
    assert e[e.lap == 15].groupby("driver").k.max().eq(10).all() and (e.lap + e.k).max() == 40

def test_history_measures_the_wear():
    assert abs(forecast.history(laps()).slope.mean() - 0.05) < 0.01

def test_safety_cars_and_red_flags_are_found():
    at = lambda s: pd.Timestamp("2026-01-01T12:00:00Z") + pd.Timedelta(seconds=s)
    rc = pd.DataFrame([dict(date=at(0), message="SAFETY CAR DEPLOYED"), dict(date=at(300), message="SAFETY CAR IN THIS LAP"), dict(date=at(900), message="RED FLAG", flag="RED"), dict(date=at(2000), message="GREEN LIGHT", flag="GREEN")])
    got = stint_data.slow_periods(rc)
    assert [(a, b) for a, b in got] == [(at(0), at(340)), (at(900), at(2040))]
