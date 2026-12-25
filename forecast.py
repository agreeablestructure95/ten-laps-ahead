"""Forecasts a driver's next ten laps on the same tyres, from what is known at the end of a lap.
Train 2023-24, choose and calibrate on 2025, test on every 2026 race.
Usage: python forecast.py LAPS.pkl OUT_DIR"""
import json, sys, warnings
import lightgbm as lgb, numpy as np, pandas as pd
warnings.filterwarnings("ignore")
AHEAD = 10

def history(d):
    """How fast each compound went off at each circuit in earlier seasons, for use as a prior.
    Seconds per lap of tyre age, with the car getting lighter already in it."""
    rows = []
    for (year, circuit, comp), g in d[d.clean].groupby(["year", "circuit", "compound"]):
        s = [np.polyfit(x.age, x.lap_duration, 1)[0] for _, x in g.groupby(["driver_number", "stint_number"]) if len(x) >= 8]
        if len(s) >= 3: rows.append((year, circuit, comp, np.median(s), len(s)))
    return pd.DataFrame(rows, columns=["year", "circuit", "compound", "slope", "n"])

def examples(d, hist, every=False):
    """One row per lap driven and lap ahead. For scoring, only laps that turned out clean;
    with `every`, all of the next ten, as the page shows them."""
    out = []
    fallback = hist.groupby(["year", "compound"]).slope.median()
    for (race, drv), g in d.sort_values("lap_number").groupby(["race", "driver_number"]):
        year, circuit = g.year.iloc[0], g.circuit.iloc[0]
        for stint, s in g.groupby("stint_number"):
            lap, t, ok, use, age = (s[c].to_numpy() for c in ("lap_number", "lap_duration", "clean", "usable", "age"))
            comp, total = s.compound.iloc[0], s.laps.iloc[0]
            if comp not in ("SOFT", "MEDIUM", "HARD") or not every and ok.sum() < 5: continue
            past = hist[(hist.year < year) & (hist.circuit == circuit) & (hist.compound == comp)]
            prior = np.average(past.slope, weights=past.n) if len(past) else fallback[fallback.index.get_level_values(0) < max(year, 2024)].xs(comp, level=1).mean() if len(hist[hist.year < max(year, 2024)]) else 0
            for i in range(2, len(s) if every else len(s) - 1):
                seen = np.flatnonzero(use[: i + 1])
                if len(seen) < 3 or i - seen[-1] > 2: continue
                last = t[seen[-3:]]; base = np.median(last)
                w = seen[-8:]; slope = np.polyfit(lap[w], t[w], 1)[0] if len(w) >= 4 else np.nan
                for k in range(1, AHEAD + 1):
                    j = i + k
                    there = j < len(s) and lap[j] == lap[i] + k and ok[j]
                    if every and lap[i] + k > total: break
                    if not every and (j >= len(s) or lap[j] != lap[i] + k): break
                    if not every and not there: continue
                    out.append((race, year, drv, stint, lap[i], k, comp, age[i], age[i] + k, lap[i] / total, total - lap[i] - k, base, t[seen[-1]] - base, slope, np.ptp(last), len(seen), prior, prior * k, s.track_temperature.iloc[i], s.track_temperature.iloc[i] - s.track_temperature.iloc[0], t[j] if there else np.nan))
    e = pd.DataFrame(out, columns="race year driver stint lap k compound age age_then done left base last_gap slope spread seen prior prior_k temp temp_change actual".split())
    e["compound"] = pd.Categorical(e.compound, ["SOFT", "MEDIUM", "HARD"])
    # what the field's pace has done over three laps: rubber going down, weather. The lap before is
    # used because cars behind haven't finished this one yet.
    c = d[d.usable].copy(); c["prev"] = c.groupby(["race", "driver_number", "stint_number"]).lap_duration.shift(3)
    e["field"] = [*pd.MultiIndex.from_arrays([e.race, e.lap - 1]).map((c.lap_duration - c.prev).groupby([c.race, c.lap_number]).median())]
    return e

X = "k compound age age_then done left last_gap slope spread seen prior prior_k temp temp_change field".split()
BASE = dict(n_estimators=700, learning_rate=0.03, num_leaves=31, min_child_samples=200, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5, verbose=-1, n_jobs=2, random_state=0)

def baselines(e):
    trend = e.base + e.slope.fillna(0).clip(-0.15, 0.25) * (e.k + 1)
    return {"Same as the last lap": e.base + e.last_gap, "Median of the last three": e.base, "Continue the stint's trend": trend, "Circuit history": e.base + e.prior * (e.k + 1)}

if __name__ == "__main__":
    d, out = pd.read_pickle(sys.argv[1]), sys.argv[2]
    hist = history(d); e = examples(d, hist); y = e.actual - e.base
    tr, va, te = e.year <= 2024, e.year == 2025, e.year == 2026
    print(len(e), "forecasts:", tr.sum(), va.sum(), te.sum(), flush=True)
    m = lgb.LGBMRegressor(objective="l1", **BASE).fit(e[X][tr], y[tr], eval_set=[(e[X][va], y[va])], callbacks=[lgb.early_stopping(60, verbose=False)])
    lo, hi = (lgb.LGBMRegressor(objective="quantile", alpha=a, **{**BASE, "n_estimators": 300}).fit(e[X][tr], y[tr]) for a in (0.1, 0.9))
    p, a, b = m.predict(e[X]), lo.predict(e[X]), hi.predict(e[X])
    # widen the band until it holds 80% of 2025
    miss = np.maximum(a - y, y - b)[va]; wide = np.quantile(miss, 0.8); a, b = a - wide, b + wide
    res = {}
    for name, part in (("2025", va), ("2026", te)):
        t = e[part]; mae = lambda q: float(np.mean(np.abs(q[part] - t.actual)))
        r = {n: mae(q) for n, q in baselines(e).items()}; r["Model"] = mae(e.base + p)
        r["by_k"] = {n: [float(np.mean(np.abs(q[part & (e.k == k)] - e.actual[part & (e.k == k)]))) for k in range(1, 11)] for n, q in {**baselines(e), "Model": e.base + p}.items()}
        r["band"] = float(np.mean((y[part] >= a[part]) & (y[part] <= b[part]))); r["band_width"] = float(np.mean((b - a)[part])); r["n"] = int(part.sum()); r["races"] = int(t.race.nunique())
        won = t.assign(m=np.abs(p[part] + t.base - t.actual), b=np.abs(t.base - t.actual)).groupby("race")[["m", "b"]].mean(); r["races_won"] = int((won.m < won.b).sum())
        res[name] = r; print(name, {k: round(v, 3) if isinstance(v, float) else v for k, v in r.items() if k != "by_k"}); print("   by laps ahead", {n: [round(x, 2) for x in v] for n, v in r["by_k"].items() if n in ("Model", "Median of the last three")})
    imp = sorted(zip(X, m.booster_.feature_importance("gain")), key=lambda x: -x[1]); print([(n, round(g / sum(v for _, v in imp), 2)) for n, g in imp[:8]], "trees", m.best_iteration_)
    json.dump(res, open(f"{out}/results.json", "w"), indent=1)
    # every forecast for the test season, for the page
    f = examples(d[d.year == 2026], hist, every=True); q = f[X]
    f["p"], f["lo"], f["hi"] = f.base + m.predict(q), f.base + lo.predict(q) - wide, f.base + hi.predict(q) + wide
    f.to_pickle(f"{out}/forecasts.pkl"); e[te].assign(p=(e.base + p)[te]).to_pickle(f"{out}/scored.pkl")
