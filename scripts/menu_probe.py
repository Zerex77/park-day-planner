import json, urllib.request
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"}
j = json.loads(urllib.request.urlopen(urllib.request.Request("https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/das-stakehaus/menu.html", headers=H), timeout=40).read().decode())
def find(o, path=""):
    if isinstance(o, dict):
        if "sections" in o: print("SECTIONS AT", path, "keys", list(o)[:20]); print("SAMPLE", json.dumps(o["sections"][:1])[:2500]); return True
        return any(find(v, path + "/" + k) for k, v in o.items())
    if isinstance(o, list): return any(find(v, path + "[]") for v in o)
find(j)
