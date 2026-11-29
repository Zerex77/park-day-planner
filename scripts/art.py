"""Make consistent studio-style images for planner items with Nano Banana 2 Lite (gemini-3.1-flash-lite-image).
Runs in GitHub Actions when the GEMINI_API_KEY secret is set. Skips anything already made, so re-runs are cheap.
About $0.034 per image; the full catalog (~290 items) is roughly $10, once."""
import base64, io, json, os, sys, time, urllib.request
from PIL import Image
KEY = os.environ.get("GEMINI_API_KEY")
MODEL = os.environ.get("ART_MODEL", "gemini-3.1-flash-lite-image")
LIMIT = int(os.environ.get("ART_LIMIT", "60"))
if not KEY:
    print("No GEMINI_API_KEY secret set; nothing to do."); sys.exit(0)
cat = json.load(open("art/catalog.json"))
idx = json.load(open("art/index.json")) if os.path.exists("art/index.json") else {}
SUBJECT = {"ride": "ONE single iconic object or prop that instantly says what the theme park ride \"{n}\" ({p}) is about, the way an emoji would (for example: a mine cart spilling gems, a glowing futuristic lightcycle, a pirate treasure chest, a ghostly candelabra). Not a model of the ride, track, building or scenery",
           "show": "ONE single iconic object that sums up the theme park show \"{n}\" ({p}), the way an emoji would (for example: a firework burst on a stick, a microphone, a tiny spotlight, a parade drum). No stage, no scenery",
           "dining": "ONE signature dish you would order at \"{n}\" ({p}), piled high and over the top, like a fantasy version of it",
           "snack": "the signature treat \"{n}\" from {p}, made extra magical and whimsical"}
STYLE = ("Whimsical, fantastical 3D illustration in a glossy collectible toy style, like a premium Pixar-style render: "
         "rounded chunky shapes, bold saturated candy colors, a little magical sparkle and glow, playful and joyful. "
         "The object is large, centered and fills about two thirds of the frame, slightly tilted for personality. "
         "Soft studio lighting from the upper left, gentle contact shadow, on a smooth seamless pastel gradient backdrop (soft peach blending into lavender) that fills the whole frame. "
         "Clean, simple, consistent app-icon-like composition, square. No text, no logos, no people, no trademarked characters.")
HINTS = {"tianas-bayou-adventure": "a log flume boat splashing through bayou water with a lily pad and a firefly",
         "tron-lightcycle-run": "a sleek glowing neon futuristic motorcycle (lightcycle)",
         "haunted-mansion": "a cute friendly ghost holding a glowing candelabra"}
made = 0
for it in cat:
    if made >= LIMIT: break
    if it["slug"] in idx: continue
    prompt = (f"ONE single iconic object: {HINTS[it['slug']]}" if it["slug"] in HINTS else SUBJECT[it["type"]].format(n=it["name"], p=it["park"])) + ". " + STYLE
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1"}}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                                 data=json.dumps(body).encode(), headers={"content-type": "application/json", "x-goog-api-key": KEY})
    try:
        res = json.load(urllib.request.urlopen(req, timeout=120))
        parts = res["candidates"][0]["content"]["parts"]
        data = next(p["inlineData"]["data"] for p in parts if "inlineData" in p)
    except Exception as e:
        print("skip", it["name"], e); time.sleep(2); continue
    im = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB").resize((640, 640), Image.LANCZOS)
    fn = it["slug"] + ".webp"
    im.save("art/" + fn, "WEBP", quality=82)
    idx[it["slug"]] = fn; made += 1
    print("made", it["name"])
    json.dump(idx, open("art/index.json", "w"), indent=0)
print(f"{made} new images, {len(idx)}/{len(cat)} total")
