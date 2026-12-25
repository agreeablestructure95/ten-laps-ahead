"""Turns the raw OpenF1 files into one row per lap, marking which laps are clean racing laps."""
import json, os
import numpy as np, pandas as pd

DRY = {"SOFT", "MEDIUM", "HARD"}

def read(folder, key, kind):
    p = f"{folder}/{key}-{kind}.json"
    return pd.DataFrame(json.load(open(p))) if os.path.exists(p) else pd.DataFrame()

def slow_periods(rc):
    """Times when the field was held back: safety cars, virtual safety cars and red flags."""
    out, start = [], None
    for _, m in rc.sort_values("date").iterrows():
        text, flag = str(m.get("message") or "").upper(), str(m.get("flag") or "").upper()
        if "DEPLOYED" in text and "SAFETY CAR" in text or flag == "RED": start = start or m["date"]
        elif start is not None and ("SAFETY CAR IN THIS LAP" in text or "VSC ENDING" in text or "VIRTUAL SAFETY CAR ENDING" in text or flag == "GREEN" or flag == "CLEAR" and m.get("scope") == "Track"):
            out.append((start, m["date"] + pd.Timedelta(seconds=40))); start = None
    if start is not None: out.append((start, start + pd.Timedelta(hours=3)))
    return out

def race(folder, s):
    key = s["session_key"]
    laps, stints, weather, rc, drivers = (read(folder, key, k) for k in ("laps", "stints", "weather", "race_control", "drivers"))
    if min(len(laps), len(stints), len(weather), len(rc)) == 0: return None
    laps = laps[["driver_number", "lap_number", "date_start", "lap_duration", "is_pit_out_lap"]].copy()
    laps["date_start"] = pd.to_datetime(laps["date_start"], format="ISO8601", utc=True)
    for d in (weather, rc): d["date"] = pd.to_datetime(d["date"], format="ISO8601", utc=True)
    laps = laps.dropna(subset=["date_start"]).sort_values("date_start")
    w = weather.sort_values("date")[["date", "track_temperature", "air_temperature", "rainfall"]]
    laps = pd.merge_asof(laps, w, left_on="date_start", right_on="date", direction="nearest").drop(columns="date")

    stints = stints.dropna(subset=["lap_start"]).sort_values(["driver_number", "lap_start", "stint_number"]).drop_duplicates(["driver_number", "lap_start"], keep="last")
    stints["lap_start"] = stints["lap_start"].astype(int)
    laps = laps.sort_values("lap_number")
    laps = pd.merge_asof(laps, stints[["driver_number", "lap_start", "stint_number", "compound", "tyre_age_at_start"]].sort_values("lap_start"), left_on="lap_number", right_on="lap_start", by="driver_number")
    laps["age"] = laps["tyre_age_at_start"].fillna(0) + laps["lap_number"] - laps["lap_start"]
    laps = laps.sort_values(["driver_number", "lap_number"])
    laps["in_lap"] = laps.groupby("driver_number")["stint_number"].shift(-1).ne(laps["stint_number"]) & laps.groupby("driver_number")["stint_number"].shift(-1).notna()
    laps["out_lap"] = laps["is_pit_out_lap"].fillna(False).astype(bool) | (laps["lap_number"] == laps["lap_start"])

    slow = np.zeros(len(laps), bool)
    end = laps["date_start"] + pd.to_timedelta(laps["lap_duration"].fillna(95), unit="s")
    for a, b in slow_periods(rc): slow |= ((laps["date_start"] < b) & (end > a)).to_numpy()
    laps["slow"] = slow
    ok = laps["lap_duration"].notna() & ~laps["in_lap"] & ~laps["out_lap"] & ~laps["slow"] & (laps["lap_number"] > 1) & laps["compound"].isin(DRY) & (laps["rainfall"] == 0)
    # an error or a slow car ahead: well off the driver's own pace over nearby laps
    near = laps["lap_duration"].where(ok).groupby(laps["driver_number"]).transform(lambda x: x.rolling(9, center=True, min_periods=3).median())
    # the same test with only the laps driven so far: all that is known when a forecast is made
    past = laps["lap_duration"].where(ok).groupby(laps["driver_number"]).transform(lambda x: x.rolling(9, min_periods=1).median())
    laps["usable"] = ok & (laps["lap_duration"] < past * 1.025) & (laps["lap_duration"] > past * 0.97)
    laps["clean"] = ok & (laps["lap_duration"] < near * 1.025) & (laps["lap_duration"] > near * 0.97)

    names = drivers.set_index("driver_number") if len(drivers) else pd.DataFrame()
    laps["driver"] = laps["driver_number"].map(names.get("name_acronym", {})); laps["team"] = laps["driver_number"].map(names.get("team_name", {}))
    laps["race"], laps["year"], laps["circuit"], laps["location"], laps["country"] = key, s["year"], s["circuit_key"], s["location"], s["country_name"]
    laps["date"] = s["date_start"][:10]; laps["laps"] = int(laps["lap_number"].max())
    return laps[["race", "date", "year", "circuit", "location", "country", "driver_number", "driver", "team", "lap_number", "laps", "lap_duration", "stint_number", "compound", "age", "track_temperature", "air_temperature", "rainfall", "in_lap", "out_lap", "slow", "clean", "usable"]]

def load(folder):
    sessions = json.load(open(f"{folder}/sessions.json"))
    parts = [r for s in sessions if (r := race(folder, s)) is not None]
    return pd.concat(parts, ignore_index=True)

if __name__ == "__main__":
    import sys
    d = load(sys.argv[1]); d.to_pickle(sys.argv[2])
    g = d.groupby("race").agg(year=("year", "first"), where=("location", "first"), rows=("clean", "size"), clean=("clean", "sum"), slow=("slow", "sum"), drivers=("driver", "nunique"))
    print(len(d), "laps,", int(d.clean.sum()), "clean, from", d.race.nunique(), "races"); print(g.groupby("year")[["rows", "clean", "slow"]].sum()); print(g[g.clean < 300])
