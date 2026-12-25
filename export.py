"""Writes the page's data: one small file per 2026 race, and the scores.
Usage: python export.py LAPS.pkl RAW_DIR WORK_DIR web/data"""
import json, os, sys
import numpy as np, pandas as pd

NAMES = {10: "Melbourne", 49: "Shanghai", 46: "Suzuka", 151: "Miami", 23: "Montréal", 22: "Monaco", 15: "Barcelona", 19: "Red Bull Ring", 2: "Silverstone", 7: "Spa", 4: "Hungaroring",
         55: "Zandvoort", 39: "Monza", 153: "Madrid", 144: "Baku", 12: "Sepang", 61: "Singapore", 9: "Austin", 65: "Mexico City", 14: "Interlagos", 152: "Las Vegas", 150: "Lusail", 70: "Yas Marina"}
ms = lambda x: None if pd.isna(x) else int(round(x * 1000))

def running_order(g):
    """Who had completed each lap first."""
    g = g.sort_values(["driver_number", "lap_number"])
    done = g.groupby("driver_number").start.shift(-1).fillna(g.start + pd.to_timedelta(g.lap_duration, unit="s"))
    g = g.assign(done=done).dropna(subset=["done"])
    return [g[g.lap_number == n].sort_values("done").driver_number.astype(int).tolist() for n in range(1, int(g.laps.max()) + 1)]

def main(laps, raw, work, out):
    os.makedirs(out, exist_ok=True)
    d = pd.read_pickle(laps); d = d[d.year == 2026]; f = pd.read_pickle(f"{work}/forecasts.pkl"); scored = pd.read_pickle(f"{work}/scored.pkl")
    index = []
    for race, g in d.groupby("race"):
        starts = pd.DataFrame(json.load(open(f"{raw}/{race}-laps.json")))[["driver_number", "lap_number", "date_start"]]
        starts["start"] = pd.to_datetime(starts.date_start, format="ISO8601", utc=True)
        g = g.merge(starts[["driver_number", "lap_number", "start"]], on=["driver_number", "lap_number"], how="left")
        colour = {x["driver_number"]: x.get("team_colour") or "888888" for x in json.load(open(f"{raw}/{race}-drivers.json"))}
        drivers, fr = [], f[f.race == race]
        for n, x in g.groupby("driver_number"):
            x = x.sort_values("lap_number"); fc = {}
            for lap, q in fr[fr.driver == n].groupby("lap"):
                q = q.sort_values("k"); fc[int(lap)] = [ms(q.base.iloc[0]), *([ms(v) for v in x] for x in (q.p, np.minimum(q.lo, q.p), np.maximum(q.hi, q.p)))]
            drivers.append({"n": int(n), "code": x.driver.iloc[0], "team": x.team.iloc[0], "colour": "#" + colour[n],
                            "laps": [[int(r.lap_number), ms(r.lap_duration), (r.compound or "?")[0] if isinstance(r.compound, str) else "?", int(r.age) if pd.notna(r.age) else None, int(r.clean), int(r.slow)] for r in x.itertuples()], "f": fc})
        name = NAMES[g.circuit.iloc[0]]
        json.dump({"id": int(race), "name": name, "date": g.date.iloc[0], "laps": int(g.laps.max()), "order": running_order(g), "drivers": drivers}, open(f"{out}/{race}.json", "w"), separators=(",", ":"))
        s = scored[scored.race == race]
        index.append({"id": int(race), "name": name, "date": g.date.iloc[0], "model": round(float((s.p - s.actual).abs().mean()), 3), "simple": round(float((s.base - s.actual).abs().mean()), 3)})
    json.dump({"races": sorted(index, key=lambda r: r["date"]), "results": json.load(open(f"{work}/results.json"))}, open(f"{out}/index.json", "w"), separators=(",", ":"))

if __name__ == "__main__": main(*sys.argv[1:])
