"""Downloads race laps, tyre stints, weather, pit stops and race control messages from
OpenF1 (https://openf1.org), one JSON file per race and kind.  Usage: python fetch.py DATA_DIR"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

KINDS = ["laps", "stints", "weather", "pit", "race_control", "drivers", "position"]

def get(path, **q):
    url = f"https://api.openf1.org/v1/{path}?{urllib.parse.urlencode(q)}"
    for wait in (0, 3, 10, 30, 65, 65):
        time.sleep(wait + 2.1)  # the free service allows 30 requests a minute
        try:
            with urllib.request.urlopen(url, timeout=90) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return []
            err = e
        except OSError as e: err = e
    raise err

def main(folder):
    os.makedirs(folder, exist_ok=True)
    races = [s for year in range(2023, 2027) for s in get("sessions", year=year, session_name="Race")]
    json.dump(races, open(f"{folder}/sessions.json", "w"))
    for s in races:
        for kind in KINDS:
            p = f"{folder}/{s['session_key']}-{kind}.json"
            if os.path.exists(p): continue
            try: json.dump(get(kind, session_key=s["session_key"]), open(p, "w"))
            except Exception as e: print("skipped", p, e, flush=True)
        print(s["year"], s["location"], flush=True)

if __name__ == "__main__": main(sys.argv[1])
