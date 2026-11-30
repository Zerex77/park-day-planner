#!/usr/bin/env python3
"""Park Day Planner data collector.

Runs in GitHub Actions. Samples live waits from the free ThemeParks.wiki API and keeps:
  data/history.json   - average posted wait per ride by hour of day (weekday / weekend)
                        and recent breakdown lengths in minutes
  data/locations.json - GPS location of every attraction, show and restaurant, per park
  data/state.json     - rides currently down (so breakdown lengths can be measured)
Standard library only.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta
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


def amenities(rides):
    """Restrooms, water refill and first aid inside the park, from OpenStreetMap (Overpass API)."""
    lats = [v[0] for v in rides.values()]; lons = [v[1] for v in rides.values()]
    lats.sort(); lons.sort()
    # trim outliers (parking lots, backstage) then pad a little
    lo_i, hi_i = len(lats) // 20, len(lats) - 1 - len(lats) // 20
    s, n = lats[lo_i] - 0.002, lats[hi_i] + 0.002
    w, e = lons[lo_i] - 0.002, lons[hi_i] + 0.002
    q = f"""[out:json][timeout:25];
(node["amenity"="toilets"]({s},{w},{n},{e});
 node["amenity"="drinking_water"]({s},{w},{n},{e});
 node["amenity"="first_aid"]({s},{w},{n},{e});
 node["healthcare"="first_aid"]({s},{w},{n},{e});
 way["amenity"="toilets"]({s},{w},{n},{e}););
out center;"""
    data = urllib.parse.urlencode({"data": q}).encode()
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=data,
                                 headers={"User-Agent": "park-day-planner-collector"})
    with urllib.request.urlopen(req, timeout=60) as r:
        els = json.load(r).get("elements", [])
    out = []
    for el in els:
        tags = el.get("tags", {})
        la = el.get("lat") or (el.get("center") or {}).get("lat")
        lo = el.get("lon") or (el.get("center") or {}).get("lon")
        if la is None:
            continue
        kind = "t" if tags.get("amenity") == "toilets" else "w" if tags.get("amenity") == "drinking_water" else "f"
        out.append([round(la, 6), round(lo, 6), kind])
    return out


def update_locations(ids):
    loc = load("locations.json", {})
    today = datetime.now(TZ).date().isoformat()
    if loc.get("_day") == today and loc.get("_v") == 3:
        # retry restrooms/water/first aid for parks that came back empty (the free server rate-limits)
        missing = [p for p in ids if p in loc and not loc[p].get("amen")]
        tries = loc.get("_amen_try", 0)
        if missing and tries < 8:
            for park in missing:
                try:
                    loc[park]["amen"] = amenities(loc[park]["rides"])
                except Exception as e:
                    print("amenities retry failed", park, e)
                time.sleep(8)
            loc["_amen_try"] = tries + 1
            save("locations.json", loc)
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
            old = (loc.get(park) or {}).get("amen", [])
            try:
                amen = amenities(rides)
                time.sleep(8)  # be polite to the free Overpass server
            except Exception as e:
                print("amenities failed", park, e)
                amen = old
            loc[park] = {"center": [c.get("latitude"), c.get("longitude")], "rides": rides, "amen": amen}
    loc["_day"] = today
    loc["_amen_try"] = 0
    loc["_v"] = 3  # v2 adds restaurants, v3 adds restrooms / water / first aid
    save("locations.json", loc)


UNI_PARKS = {"Universal Studios", "Islands of Adventure", "Epic Universe", "Volcano Bay"}

def vq_note(x, park=""):
    """A free virtual queue in the live feed: Disney boarding groups or Universal Virtual Line return times."""
    q = x.get("queue") or {}
    bg, rt = q.get("BOARDING_GROUP"), q.get("RETURN_TIME")
    if bg: return {"type": "boarding", "status": bg.get("allocationStatus"), "next": bg.get("nextAllocationTime"),
                   "groups": [bg.get("currentGroupStart"), bg.get("currentGroupEnd")], "est": bg.get("estimatedWait")}
    # Disney reuses RETURN_TIME for Lightning Lane, so only Universal return times are Virtual Lines
    # Universal also sends a placeholder RETURN_TIME (TEMP_FULL, no times) on nearly every ride; only count real Virtual Lines
    if rt and park in UNI_PARKS and (str(rt.get("state")).upper() == "AVAILABLE" or rt.get("returnStart")):
        return {"type": "return", "state": rt.get("state"), "ret": [rt.get("returnStart"), rt.get("returnEnd")]}
    return None


def sample(ids, hist, state, vq=None):
    now = datetime.now(TZ)
    hr, key = now.hour, ("we" if now.weekday() >= 5 else "wd")
    for park, pid in ids.items():
        try:
            live = get(f"/entity/{pid}/live").get("liveData", [])
        except Exception as e:
            print("live failed", park, e)
            continue
        prides = hist.setdefault(park, {})
        if vq is not None:
            for x in live:
                n = vq_note(x, park)
                if n: vq.setdefault(park, {})[x["name"]] = {**n, "seen": now.isoformat(timespec="minutes"), "status": x.get("status"), **({"vqStatus": n.get("status")} if n.get("status") else {})}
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
    vq = load("vq_live.json", {}).get("parks", {})
    cutoff = (datetime.now(TZ) - timedelta(days=7)).isoformat()
    vq = {p: {n: v for n, v in r.items() if v.get("seen", "") >= cutoff} for p, r in vq.items()}
    for i in range(samples):
        sample(ids, hist, state, vq)
        save("vq_live.json", {"v": 1, "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parks": {p: r for p, r in vq.items() if r}})
        save("history.json", {"v": 1, "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parks": hist})
        save("state.json", state)
        if i < samples - 1:
            time.sleep(gap)


if __name__ == "__main__":
    main()
