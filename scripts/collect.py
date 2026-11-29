#!/usr/bin/env python3
"""Park Day Planner data collector.

Runs in GitHub Actions. Samples live waits from the free ThemeParks.wiki API and keeps:
  data/history.json   - average posted wait per ride by hour of day (weekday / weekend)
                        and recent breakdown lengths in minutes
  data/locations.json - GPS location of every attraction, show and restaurant, per park
  data/state.json     - rides currently down (so breakdown lengths can be measured)
Standard library only.
"""
import json, os, re, sys, time, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

API = "https://api.themeparks.wiki/v1"
TZ = ZoneInfo("America/New_York")
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
PARKS = {  # planner name -> pattern for the API's park name
    "Magic Kingdom": r"magic kingdom", "EPCOT": r"epcot", "Hollywood Studios": r"hollywood studios",
    "Animal Kingdom": r"animal kingdom", "Universal Studios": r"universal studios florida",
    "Islands of Adventure": r"islands of adventure", "Epic Universe": r"epic universe",
    "Volcano Bay": r"volcano bay", "SeaWorld": r"seaworld orlando", "Aquatica": r"aquatica orlando",
    "LEGOLAND": r"legoland florida",
}
MAX_DT = 200  # breakdown lengths kept per ride


def get(path):
    req = urllib.request.Request(API + path, headers={"User-Agent": "park-day-planner-collector"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def load(name, default):
    try:
        with open(os.path.join(DATA, name)) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save(name, obj):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name), "w") as f:
        json.dump(obj, f, separators=(",", ":"), sort_keys=True)


def park_ids():
    ids = {}
    for d in get("/destinations")["destinations"]:
        if not re.search(r"walt disney world|orlando|florida", d["name"], re.I):
            continue
        for p in d["parks"]:
            for ours, pat in PARKS.items():
                if ours not in ids and re.search(pat, p["name"], re.I):
                    ids[ours] = p["id"]
    return ids


def update_locations(ids):
    loc = load("locations.json", {})
    today = datetime.now(TZ).date().isoformat()
    if loc.get("_day") == today and loc.get("_v") == 2:
        return
    for park, pid in ids.items():
        try:
            ent = get(f"/entity/{pid}")
            kids = get(f"/entity/{pid}/children").get("children", [])
        except Exception as e:  # keep yesterday's data if a park fails
            print("locations failed", park, e)
            continue
        c = ent.get("location") or {}
        rides = {}
        for k in kids:
            l = k.get("location") or {}
            if k.get("entityType") in ("ATTRACTION", "SHOW", "RESTAURANT") and l.get("latitude"):
                rides[k["name"]] = [round(l["latitude"], 6), round(l["longitude"], 6), k["entityType"][0]]
        if rides:
            loc[park] = {"center": [c.get("latitude"), c.get("longitude")], "rides": rides}
    loc["_day"] = today
    loc["_v"] = 2  # v2 adds restaurants
    save("locations.json", loc)


def sample(ids, hist, state):
    now = datetime.now(TZ)
    hr, key = now.hour, ("we" if now.weekday() >= 5 else "wd")
    for park, pid in ids.items():
        try:
            live = get(f"/entity/{pid}/live").get("liveData", [])
        except Exception as e:
            print("live failed", park, e)
            continue
        prides = hist.setdefault(park, {})
        for x in live:
            if x.get("entityType") != "ATTRACTION":
                continue
            name, status = x["name"], x.get("status")
            r = prides.setdefault(name, {})
            sk = park + "|" + name
            if status == "OPERATING":
                w = ((x.get("queue") or {}).get("STANDBY") or {}).get("waitTime")
                if isinstance(w, (int, float)):
                    arr = r.setdefault(key, [[0, 0] for _ in range(24)])
                    arr[hr][0] += w
                    arr[hr][1] += 1
                if sk in state:  # it was down and is back: log the breakdown length
                    mins = round((time.time() - state.pop(sk)) / 60)
                    if 2 <= mins < 600:
                        r.setdefault("dt", []).append(mins)
                        r["dt"] = r["dt"][-MAX_DT:]
            elif status == "DOWN":
                if sk not in state:
                    since = x.get("lastUpdated")
                    try:
                        t = datetime.fromisoformat(since.replace("Z", "+00:00")).timestamp()
                    except Exception:
                        t = time.time()
                    state[sk] = min(t, time.time())
            elif sk in state:  # closed for the night or refurb: not a breakdown
                state.pop(sk)


def main():
    samples = int(os.environ.get("SAMPLES", sys.argv[1] if len(sys.argv) > 1 else 1))
    gap = int(os.environ.get("GAP", 840))
    ids = park_ids()
    print("parks:", ", ".join(ids))
    update_locations(ids)
    hist = load("history.json", {}).get("parks", {})
    state = load("state.json", {})
    for i in range(samples):
        sample(ids, hist, state)
        save("history.json", {"v": 1, "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parks": hist})
        save("state.json", state)
        if i < samples - 1:
            time.sleep(gap)


if __name__ == "__main__":
    main()
