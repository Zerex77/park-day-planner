import re, json, time, urllib.request
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40); return r.status, r.read().decode("utf-8", "replace")
    except Exception as e: return 0, str(e)
W = "https://api.themeparks.wiki/v1"
d = json.loads(get(W + "/destinations")[1])
for x in d["destinations"]:
    if "Universal" in x["name"] and "Orlando" in x["name"]:
        for p in x["parks"]:
            if not re.search("Epic|Studios Florida", p["name"]): continue
            ch = json.loads(get(f"{W}/entity/{p['id']}/children")[1])["children"]
            for c in [c for c in ch if c.get("entityType") == "RESTAURANT"][:8]:
                print("WIKI", p["name"], "|", c["name"], "|", c.get("externalId"), "|", json.dumps({k: v for k, v in c.items() if k not in ("location",)})[:300])
B = "https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/"
for s in ["illuminations-minion-cafe/menu", "illuminations-minion-cafe/pick-up-menu", "finnegans-bar-and-grill/menu", "finnegans-bar-and-grill/lunch-and-dinner-menu", "das-stakehaus/menu", "epic-universe/das-stakehaus/menu", "the-leaky-cauldron/menu", "leaky-cauldron/menu", "mythos-restaurant/menu", "mythos/menu", "wimpys/menu"]:
    st, b = get(B + s + ".html"); print("PAGE", s, st, len(b), b[:60].replace("\n", " ")); time.sleep(1)
