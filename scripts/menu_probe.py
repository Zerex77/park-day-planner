import json, re, urllib.request, collections
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"}
b = urllib.request.urlopen(urllib.request.Request("https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/das-stakehaus/menu.html", headers=H), timeout=40).read().decode()
j = json.loads(b); keys = collections.Counter()
def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            if re.search(r"menu|dish|item|price|title|health|section|subhead", k, re.I): keys[k] += 1
            walk(v, path + "/" + k)
    elif isinstance(o, list):
        for v in o: walk(v, path)
walk(j); print("KEYS", keys.most_common(40))
i = b.find("Price"); print("PRICE CONTEXT", b[i-1500:i+400])
for name in ["Finnegan", "Kohola", "Chez Alcatraz"]:
    pass
for s in ["finnegans-bar-grill", "finnegans", "finnegans-bar-and-grill-menu", "chez-alcatraz-menu"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request(f"https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/{s}/menu.html", headers=H), timeout=40).read().decode()
        print("SLUG", s, r[:40])
    except Exception as e: print("SLUG", s, e)
