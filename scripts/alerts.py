#!/usr/bin/env python3
"""Park Day Planner phone alerts.

Runs in GitHub Actions. Phones that turn on "alerts when the app is closed" save a Web Push
subscription and their watched rides in Firebase at /push/<id>. This checks live waits every
2 minutes and sends a push when a watched ride drops under the phone's limit or comes back up.

Needs repo secrets VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY (see README). Without them it does nothing.
"""
import json, os, re, sys, time, urllib.request
from datetime import datetime, timezone

DB = "https://park-day-planner-default-rtdb.firebaseio.com"
API = "https://api.themeparks.wiki/v1"
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
PUB, PRIV = os.environ.get("VAPID_PUBLIC_KEY", "").strip(), os.environ.get("VAPID_PRIVATE_KEY", "").strip()
PARKS = {"Magic Kingdom": r"magic kingdom", "EPCOT": r"epcot", "Hollywood Studios": r"hollywood studios",
         "Animal Kingdom": r"animal kingdom", "Universal Studios": r"universal studios florida",
         "Islands of Adventure": r"islands of adventure", "Epic Universe": r"epic universe",
         "Volcano Bay": r"volcano bay", "SeaWorld": r"seaworld orlando", "Aquatica": r"aquatica orlando",
         "LEGOLAND": r"legoland florida"}
RUN_MIN = int(os.environ.get("RUN_MINUTES", "14"))


def req(url, method="GET", body=None):
    data = None if body is None else json.dumps(body).encode()
    r = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": "park-day-planner-alerts", "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=30) as f:
        return json.load(f)


def nk(s):
    s = re.sub(r"[™®©]", "", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"^the\s+", "", s))


def publish_key():
    """The app reads the public key from data/push.json to know phone alerts are available."""
    p = os.path.join(DATA, "push.json")
    want = {"key": PUB}
    try:
        if json.load(open(p)) == want:
            return
    except Exception:
        pass
    json.dump(want, open(p, "w"))


_ids = {}
def park_ids():
    if _ids:
        return _ids
    for d in req(API + "/destinations").get("destinations", []):
        for pk in d.get("parks", []):
            for name, pat in PARKS.items():
                if re.search(pat, pk.get("name", ""), re.I) and name not in _ids:
                    _ids[name] = pk["id"]
    return _ids


def live(park):
    pid = park_ids().get(park)
    if not pid:
        return {}
    out = {}
    for x in req(f"{API}/entity/{pid}/live").get("liveData", []):
        if x.get("entityType") != "ATTRACTION":
            continue
        out[nk(x.get("name"))] = {"name": x.get("name"), "status": x.get("status"),
                                  "wait": ((x.get("queue") or {}).get("STANDBY") or {}).get("waitTime")}
    return out


def find(L, name):
    k = nk(name)
    if k in L:
        return L[k]
    for kk, v in L.items():
        if len(kk) > 4 and (k in kk or kk in k):
            return v
    return None


def send(sub, title, body, url):
    from pywebpush import webpush, WebPushException
    try:
        webpush(subscription_info=sub, data=json.dumps({"title": title, "body": body, "url": url}),
                vapid_private_key=PRIV, vapid_claims={"sub": "mailto:alerts@parkdayplanner.app"}, ttl=600)
        return True
    except WebPushException as e:
        code = getattr(e.response, "status_code", 0)
        return "gone" if code in (404, 410) else False


def tick():
    subs = req(f"{DB}/push.json") or {}
    now = time.time() * 1000
    parks = {w.get("park") for s in subs.values() for w in (s.get("watches") or {}).values() if w.get("park")}
    waits = {}
    for p in parks:
        try:
            waits[p] = live(p)
        except Exception as e:
            print("live failed", p, e)
    sent = 0
    for sid, s in subs.items():
        sub, watches = s.get("sub"), s.get("watches") or {}
        if not sub or not watches:
            continue
        if now - (s.get("seen") or 0) > 3 * 86400e3:   # phone hasn't opened the app in 3 days
            req(f"{DB}/push/{sid}.json", "DELETE"); continue
        mx = s.get("max") or 30
        for wk, w in watches.items():
            x = find(waits.get(w.get("park"), {}), w.get("name", ""))
            if not x:
                continue
            ok = x["status"] == "OPERATING" and (w.get("reopen") or (x["wait"] is not None and x["wait"] <= mx))
            if ok and not w.get("fired"):
                title = f"Go now: {x['name']}"
                body = "It's back up and running." if w.get("reopen") else f"Down to {x['wait']} min. Your limit is {mx}."
                r = send(sub, title, body, "./#waits")
                if r == "gone":
                    req(f"{DB}/push/{sid}.json", "DELETE"); break
                if r:
                    sent += 1
                    if w.get("reopen"):
                        req(f"{DB}/push/{sid}/watches/{wk}.json", "DELETE")
                    else:
                        req(f"{DB}/push/{sid}/watches/{wk}/fired.json", "PUT", True)
            elif not ok and w.get("fired"):
                req(f"{DB}/push/{sid}/watches/{wk}/fired.json", "PUT", False)
    print(datetime.now(timezone.utc).isoformat(timespec="seconds"), f"subs={len(subs)} parks={len(parks)} sent={sent}")


def main():
    if not (PUB and PRIV):
        print("Phone alerts are off: add VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY repo secrets to turn them on.")
        return
    publish_key()
    end = time.time() + RUN_MIN * 60
    while True:
        try:
            tick()
        except Exception as e:
            print("tick failed", e)
        if time.time() + 120 > end:
            break
        time.sleep(120)


if __name__ == "__main__":
    main()
