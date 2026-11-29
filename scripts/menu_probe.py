import re, urllib.request
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"}
def get(u):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40).read().decode("utf-8", "replace")
    except Exception as e: return "ERR " + str(e)
for s in ["finnegans-bar-and-grill", "das-stakehaus", "illuminations-minion-cafe", "kohola-reef-restaurant", "chez-alcatraz", "moes-tavern", "the-leaky-cauldron", "mythos-restaurant"]:
    b = get(f"https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/{s}.html")
    links = sorted(set(re.findall(r"things-to-do/dining/" + re.escape(s) + r"/([a-z0-9-]+)\.html", b)))
    alt = sorted(set(re.findall(r"things-to-do/dining/([a-z0-9-]+)/[a-z-]*menu[a-z-]*\.html", b)))
    print(s, len(b), b[:80].replace("\n", " "), "| menu pages:", links, "| other:", alt[:10])
