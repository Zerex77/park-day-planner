"""One-off probe: what do Disney's and Universal's menu endpoints return from a GitHub runner?"""
import json, re, urllib.request
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1", "Accept": "application/json,text/html;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
def get(u, n=1500):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40); b = r.read().decode("utf-8", "replace")
        print(f"\n### {r.status} {u} ({len(b)} bytes)\n{b[:n]}"); return b
    except Exception as e:
        print(f"\n### FAIL {u}: {e}"); return ""
W = "https://api.themeparks.wiki/v1"
d = json.loads(get(W + "/destinations", 0))
mk = next(p for x in d["destinations"] for p in x["parks"] if "Magic Kingdom" in p["name"])
ch = json.loads(get(f"{W}/entity/{mk['id']}/children", 0))
rs = [c for c in ch["children"] if c.get("entityType") == "RESTAURANT"]
print("\nMK restaurants:", len(rs)); print(json.dumps(rs[:3], indent=1))
for c in rs[:2]:
    print(json.dumps(json.loads(get(f"{W}/entity/{c['id']}", 0)), indent=1)[:1500])
ids = [re.match(r"\d+", str(c.get("externalId", ""))) for c in rs]
fid = next((m.group(0) for m in ids if m), "90002606")
for u in [f"https://disneyworld.disney.go.com/dining/dinemenu/api/menu?searchTerm={fid}&language=en-us",
          f"https://disneyworld.disney.go.com/dining/dinemenu/api/menu?searchTerm=90002606&language=en-us",
          "https://disneyworld.disney.go.com/dining/magic-kingdom/be-our-guest-restaurant/menus/"]:
    b = get(u, 3000)
    for k in ["dinemenu", "menuType", "allerg", "Allergy", "api/"]:
        if k in b: print("   contains", k, "x", b.count(k), "e.g.", b[b.index(k)-120:b.index(k)+160].replace("\n", " "))
b = get("https://www.universalorlando.com/web/en/us/things-to-do/dining", 0)
sl = sorted(set(re.findall(r"/things-to-do/dining/([a-z0-9-]+)", b)))
print("\nUniversal dining slugs:", len(sl), sl[:400])
get("https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/wimpys/menu.html", 400)
