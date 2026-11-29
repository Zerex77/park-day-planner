"""Nightly menu collector: official Disney World and Universal Orlando restaurant menus, including allergy-friendly menus.
Allergen information is kept exactly as the parks publish it. Nothing is inferred from dish names or ingredients.
Writes data/menus.json (restaurant -> meal periods -> sections -> items)."""
import json, re, time, urllib.request, datetime, html
H = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
     "Accept": "application/json,text/html;q=0.9,*/*;q=0.8", "Accept-Language": "en-US,en;q=0.9"}
W = "https://api.themeparks.wiki/v1"
PARKS = {"Magic Kingdom": r"magic kingdom", "EPCOT": r"epcot", "Hollywood Studios": r"hollywood studios", "Animal Kingdom": r"animal kingdom",
         "Universal Studios": r"universal studios florida", "Islands of Adventure": r"islands of adventure", "Epic Universe": r"epic universe", "Volcano Bay": r"volcano bay"}
def get(u, tries=3):
    for k in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=40)
            return r.read().decode("utf-8", "replace")
        except Exception as e:
            if k == tries - 1: print("  fail", u, e); return None
            time.sleep(2 + 3 * k)
clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(s or "")))).strip()
def price(v):
    try: return round(float(str(v).replace("$", "").replace(",", "")), 2)
    except Exception: return None
# ---------- allergen parsing: only explicit statements on the parks' own allergy-friendly menus ----------
ALG = [("Gluten/Wheat", r"gluten|wheat"), ("Milk", r"milk|dairy"), ("Egg", r"\begg"), ("Peanut", r"peanut"), ("Tree Nut", r"tree ?nut"),
       ("Fish", r"\bfish\b(?!/shellfish)|fish(?=/shellfish)"), ("Shellfish", r"shellfish"), ("Soy", r"\bsoy"), ("Sesame", r"sesame"), ("Coconut", r"coconut")]
def allergens_in(phrase):
    p = phrase.lower(); out = []
    for name, rx in ALG:
        if re.search(rx, p): out.append(name)
    return out
def disney_af(section, title, desc):
    """Return the allergens an item is officially listed as friendly for, or [] if the menu makes no such statement."""
    tags = []
    m = re.search(r"\(\s*for ([^)]*?)allerg", desc, re.I)               # "(For Fish/Shellfish, Peanut/Tree Nut, Sesame Allergies)"
    if m: tags += allergens_in(m.group(1))
    m = re.search(r"[-–]\s*([A-Za-z/ ,&]+?)\s+allergy[- ]friendly\s*$", title, re.I)  # "Pancakes - Milk Allergy-Friendly"
    if m: tags += allergens_in(m.group(1))
    m = re.search(r"([A-Za-z/ ,&]+?)\s+allergy[- ]friendly", section, re.I)  # "Gluten/Wheat Allergy-Friendly Lunch"
    if m and not tags: tags += allergens_in(m.group(1))
    return sorted(set(tags), key=[a for a, _ in ALG].index)
SHOWN = False
def disney(fid, park):
    b = get(f"https://disneyworld.disney.go.com/dining/dinemenu/api/menu?searchTerm={fid}&language=en-us")
    if not b: return None
    try: j = json.loads(b)
    except Exception: return None
    seo = (j.get("seoMenu") or [{}])[0]; url = (seo.get("hasMenu") or {}).get("url") or ""
    global SHOWN
    if not SHOWN:
        for mp in j.get("mealPeriods") or []:
            for g in mp.get("groups") or []:
                for it in g.get("items") or []:
                    if it.get("prices") and not SHOWN: print("SAMPLE PRICE", json.dumps(it)[:600]); SHOWN = True
    periods = []
    for mp in j.get("mealPeriods") or []:
        secs = []
        for g in mp.get("groups") or []:
            sname = clean(g.get("name")); allergy = bool(re.search(r"allerg", sname, re.I))
            items = []
            for it in g.get("items") or []:
                t, d = clean(it.get("title")), clean(it.get("description"))
                if not t: continue
                ps = [price(p.get("withoutTax") or p.get("price") or p.get("value")) if isinstance(p, dict) else price(p) for p in (it.get("prices") or [])]
                ps = [p for p in ps if p]
                row = {"n": t}
                if d: row["d"] = d
                if ps: row["p"] = min(ps)
                af = disney_af(sname, t, d) if (allergy or re.search(r"allerg", t + d, re.I)) else []
                if af: row["af"] = af
                if re.search(r"speak to a cast member|allergy-friendly request", t, re.I): row["note"] = 1
                items.append(row)
            if items: secs.append({"n": sname, "a": 1 if allergy else 0, "i": items})
        if secs: periods.append({"n": clean(mp.get("label") or mp.get("name")), "s": secs})
    if not periods: return None
    return {"park": park, "src": "Walt Disney World", "url": url, "cuisine": seo.get("servesCuisine") or "", "price": seo.get("priceRange") or "",
            "style": clean((j.get("mealPeriods") or [{}])[0].get("serviceStyle")), "periods": periods}
def walk(o):
    """Yield every menu section dict ({Subheading, DishDetails}) anywhere in Universal's CMS export."""
    if isinstance(o, dict):
        if "DishDetails" in o: yield o
        for v in o.values(): yield from walk(v)
    elif isinstance(o, list):
        for v in o: yield from walk(v)
def fv(d, key):
    v = d.get(key) or {}
    return clean((v.get("Values") or [""])[0]) if isinstance(v, dict) else ""
def walk_new(o):
    """Newer Universal format (Epic Universe and others): Fields.sections -> items, each with heading/description/price."""
    if isinstance(o, dict):
        if o.get("Name") == "sections" and isinstance(o.get("EmbeddedValues"), list): yield o["EmbeddedValues"]
        for v in o.values(): yield from walk_new(v)
    elif isinstance(o, list):
        for v in o: yield from walk_new(v)
def uni_new(j):
    secs, seen = [], set()
    for group in walk_new(j):
        for sec in group:
            sname = fv(sec, "heading"); items = []
            for it in ((sec.get("items") or {}).get("EmbeddedValues") or []):
                t = fv(it, "heading")
                if not t: continue
                d = fv(it, "description")
                if re.search(r"allerg", t, re.I): items.append({"n": d or t, "note": 1}); continue
                row = {"n": t}
                if d: row["d"] = d
                for k, v in it.items():
                    if isinstance(v, dict) and re.search(r"price", k, re.I):
                        p = price((v.get("Values") or [""])[0])
                        if p: row["p"] = p; break
                tags = []
                for k, v in it.items():
                    if isinstance(v, dict) and re.search(r"health|diet|allerg", k, re.I):
                        tags += [clean(x.get("Description") or x.get("Title")) for x in v.get("KeywordValues") or [] if (x.get("Description") or x.get("Title"))]
                if tags: row["ut"] = tags
                items.append(row)
            key = sname + "|" + "|".join(i["n"] for i in items)
            if items and key not in seen: seen.add(key); secs.append({"n": sname or "Menu", "a": 0, "i": items})
    return secs
def uni_sections(j):
    secs, seen = [], set()
    for sec in walk(j):
        sname = clean(((sec.get("Subheading") or {}).get("Values") or [""])[0])
        items = []
        for it in (sec.get("DishDetails") or {}).get("EmbeddedValues") or []:
            t = clean(((it.get("Title") or {}).get("Values") or [""])[0])
            if not t: continue
            row = {"n": t}
            d = clean(((it.get("Description") or {}).get("Values") or [""])[0])
            if d: row["d"] = d
            p = price(((it.get("Price") or {}).get("Values") or [""])[0])
            if p: row["p"] = p
            tags = [clean(k.get("Description") or k.get("Title")) for k in (it.get("HealthAttribute") or {}).get("KeywordValues") or []]
            if tags: row["ut"] = tags
            items.append(row)
        key = sname + "|" + "|".join(i["n"] for i in items)
        if items and key not in seen: seen.add(key); secs.append({"n": sname or "Menu", "a": 0, "i": items})
    return secs
def universal(ext, name, park):
    slug = re.sub(r"^uo[r]?\.(?:[a-z]+\.)?dining\.", "", ext or "").replace("_", "-").replace(".", "-").strip("-")
    byname = re.sub(r"[^a-z0-9]+", "-", re.sub(r"[™®’']", "", name.lower())).strip("-")
    cands = []
    for s in [slug, byname]:
        cands += [s, re.sub(r"^the-", "", s), s.replace("-and-", "-"), re.sub(r"-(restaurant|cafe|grille?|bar|pickup|pick-up)$", "", s)]
    # Universal often trims the last word or two of a long name (kohola-reef-restaurant-social-club -> kohola-reef-restaurant-social)
    for s in [slug, byname, byname.replace("-and-", "-")]:
        w = [x for x in s.split("-") if x]
        for k in (1, 2):
            if len(w) - k >= 2: cands.append("-".join(w[:-k]))
    B = "https://www.universalorlando.com/contentdata/uor/en/us/things-to-do/dining/"
    for s in dict.fromkeys(c for c in cands if c):
        b = get(B + s + "/menu.html", tries=2); time.sleep(.8)
        if not b or not b.lstrip().startswith("{"): continue
        out = {"park": park, "src": "Universal Orlando", "url": f"https://www.universalorlando.com/web/en/us/things-to-do/dining/{s}", "periods": []}
        try: jj = json.loads(b); secs = uni_sections(jj) or uni_new(jj)
        except Exception: secs = []
        if secs: out["periods"].append({"n": "Menu", "s": secs})
        for page, label in [("pick-up-menu", "Mobile order"), ("breakfast-menu", "Breakfast")]:
            b2 = get(B + s + "/" + page + ".html", tries=1); time.sleep(.6)
            if b2 and b2.lstrip().startswith("{"):
                try: jj2 = json.loads(b2); s2 = uni_sections(jj2) or uni_new(jj2)
                except Exception: s2 = []
                if s2 and json.dumps(s2) != json.dumps(secs): out["periods"].append({"n": label, "s": s2})
        return out if out["periods"] else None
    return None
def main():
    d = json.loads(get(W + "/destinations"))
    menus, missing = {}, []
    for dest in d["destinations"]:
        if not re.search(r"walt disney world|universal orlando", dest["name"], re.I): continue
        for p in dest["parks"]:
            park = next((k for k, rx in PARKS.items() if re.search(rx, p["name"], re.I)), None)
            if not park: continue
            ch = json.loads(get(f"{W}/entity/{p['id']}/children") or '{"children":[]}')["children"]
            rs = [c for c in ch if c.get("entityType") == "RESTAURANT"]
            print(f"{park}: {len(rs)} restaurants")
            for c in rs:
                ext = str(c.get("externalId") or "")
                m = re.match(r"(\d+)", ext)
                r = disney(m.group(1), park) if m else universal(ext, c["name"], park)
                if r:
                    r["id"] = c["id"]
                    menus[clean(c["name"]).replace("™", "").replace("®", "").strip()] = r
                else: missing.append(f"{park}: {c['name']}")
                time.sleep(.6)
    n = sum(len(s["i"]) for r in menus.values() for pd in r["periods"] for s in pd["s"])
    out = {"_v": 1, "updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"), "restaurants": len(menus), "items": n, "r": menus}
    if len(menus) < 40:
        print(f"Only {len(menus)} menus collected; keeping yesterday's file."); return
    json.dump(out, open("data/menus.json", "w"), separators=(",", ":"), ensure_ascii=False)
    print(f"{len(menus)} restaurants, {n} items. No menu found for {len(missing)}:"); print("\n".join(missing))
main()
