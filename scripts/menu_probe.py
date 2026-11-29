import json, re, urllib.request
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1", "Accept": "application/json,text/html;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40); return r.status, r.read().decode("utf-8", "replace")
    except Exception as e: return 0, str(e)
def shape(o, d=0, k="root"):
    pad = "  " * d
    if isinstance(o, dict):
        print(f"{pad}{k}: {{{', '.join(list(o)[:25])}}}")
        for kk, v in list(o.items())[:25]:
            if isinstance(v, (dict, list)) and d < 6: shape(v, d + 1, kk)
    elif isinstance(o, list):
        print(f"{pad}{k}: [{len(o)}]")
        if o and d < 6: shape(o[0], d + 1, k + "[0]")
s, b = get("https://disneyworld.disney.go.com/dining/dinemenu/api/menu?searchTerm=90002606&language=en-us")
j = json.loads(b); shape(j)
print("\n--- allergy section sample ---")
t = json.dumps(j); i = t.find("Allergy-Friendly"); print(t[i-300:i+2200])
print("\n--- non-seo keys sample ---")
for k, v in j.items():
    if k != "seoMenu": print(k, json.dumps(v)[:1500])
s, b = get("https://disneyworld.disney.go.com/dining/dinemenu/api/menu?searchTerm=16660079&language=en-us")
print("\nBOG", s, len(b), b[:300])
for u in ["https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining.html",
          "https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/index.html",
          "https://www.universalorlando.com/web/en/us/things-to-do/dining/sitemap.xml",
          "https://www.universalorlando.com/sitemap.xml"]:
    s, b = get(u); sl = sorted(set(re.findall(r"things-to-do/dining/([a-z0-9-]+)", b)))
    print("\nUNI", s, u, len(b), "slugs", len(sl), sl[:300]); print(b[:300])
W = "https://api.themeparks.wiki/v1"; d = json.loads(get(W + "/destinations")[1])
for x in d["destinations"]:
    if "Universal" in x["name"] and "Orlando" in x["name"]:
        for p in x["parks"]:
            ch = json.loads(get(f"{W}/entity/{p['id']}/children")[1])["children"]
            rs = [c for c in ch if c.get("entityType") == "RESTAURANT"]
            print("\nWIKI", p["name"], len(rs), [(c["name"], c.get("externalId")) for c in rs[:6]])
