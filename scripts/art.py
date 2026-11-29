"""Transparent cutout art for every ride, show and restaurant (alpha-channel WebP), styled as glossy collectible toys.
Model choice:
  OPENAI_API_KEY set  -> OpenAI GPT Image with native transparent backgrounds (best edges, real soft shadows)
  else GEMINI_API_KEY -> Nano Banana 2 Lite, rendered on white, then the same image edited onto black;
                         the true alpha is computed from the white/black pair ("difference matting").
Skips anything already made, so re-runs are cheap."""
import base64, io, json, os, sys, time, urllib.request
from PIL import Image, ImageChops
import numpy as np
OPENAI = os.environ.get("OPENAI_API_KEY"); GEMINI = os.environ.get("GEMINI_API_KEY")
OPENAI_MODEL = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare")
GEMINI_MODEL = os.environ.get("ART_MODEL", "gemini-3.1-flash-lite-image")
LIMIT = int(os.environ.get("ART_LIMIT") or "60"); ONLY = [s for s in (os.environ.get("ART_ONLY") or "").split(",") if s]
if not (OPENAI or GEMINI): print("No image API key set; nothing to do."); sys.exit(0)
cat = json.load(open("art/catalog.json"))
idx = json.load(open("art/index.json")) if os.path.exists("art/index.json") else {}
SUBJECT = {"ride": "ONE single iconic object that instantly says what the theme park ride \"{n}\" ({p}) is about, the way an emoji would. Not a model of the ride, track, building or scenery",
           "show": "ONE single iconic object that sums up the theme park show \"{n}\" ({p}), the way an emoji would. No stage or scenery",
           "dining": "ONE signature dish you would order at \"{n}\" ({p}), piled high, like a fantasy version of it",
           "snack": "the signature treat \"{n}\" from {p}, made extra magical"}
HINTS = {"tianas-bayou-adventure": "a log flume boat splashing through bayou water with a lily pad and a firefly",
         "tron-lightcycle-run": "a sleek glowing neon futuristic motorcycle (lightcycle)",
         "haunted-mansion": "a cute friendly ghost holding a glowing candelabra",
         "big-thunder-mountain-railroad": "a little runaway steam locomotive racing over red desert rocks",
         "seven-dwarfs-mine-train": "a wooden mine cart spilling sparkling gems"}
STYLE = ("Whimsical, fantastical 3D illustration in a glossy collectible toy style, like a premium Pixar-style render: rounded chunky shapes, "
         "bold saturated candy colors, a little magical sparkle, playful and joyful. The object is centered, fills about two thirds of the frame, "
         "slightly tilted for personality, soft studio lighting from the upper left. Consistent app-icon-like composition, square. "
         "No text, no logos, no people, no trademarked characters.")
def post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json", **headers})
    return json.load(urllib.request.urlopen(req, timeout=180))
def openai_image(prompt):
    j = post("https://api.openai.com/v1/images/generations",
             {"model": OPENAI_MODEL, "prompt": prompt + " " + STYLE, "size": "1024x1024", "background": "transparent", "output_format": "png", "quality": "medium"},
             {"authorization": "Bearer " + OPENAI})
    return Image.open(io.BytesIO(base64.b64decode(j["data"][0]["b64_json"]))).convert("RGBA")
def gemini(parts):
    j = post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
             {"contents": [{"parts": parts}], "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1"}}},
             {"x-goog-api-key": GEMINI})
    data = next(p["inlineData"]["data"] for p in j["candidates"][0]["content"]["parts"] if "inlineData" in p)
    return Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
def gemini_matte(prompt):
    white = gemini([{"text": prompt + ". " + STYLE + " Isolated on a perfectly flat, pure white (#FFFFFF) background with no shadow on the background."}])
    buf = io.BytesIO(); white.save(buf, "PNG")
    black = gemini([{"inlineData": {"mimeType": "image/png", "data": base64.b64encode(buf.getvalue()).decode()}},
                    {"text": "Change ONLY the background to perfectly flat pure black (#000000). Keep the object exactly identical: same position, size, pose, colors, lighting and every pixel of the object. Do not add or remove anything."}])
    black = black.resize(white.size)
    W = np.asarray(white, dtype=np.float32) / 255; B = np.asarray(black, dtype=np.float32) / 255
    alpha = np.clip(1 - (W - B).max(axis=2), 0, 1)                    # opaque pixels look the same on white and black
    alpha[alpha < .04] = 0
    a3 = np.maximum(alpha[..., None], 1e-4)
    rgb = np.clip(B / a3, 0, 1)                                       # un-premultiply against black
    out = np.dstack([rgb, alpha]) * 255
    if (alpha > .5).mean() < .03 or (alpha > .5).mean() > .9: raise ValueError("matte failed (edit changed the object)")
    solid = alpha > .9; whiteish = solid & (rgb.min(axis=2) > .93)
    rows = whiteish.mean(axis=1)                                      # a leftover white "floor" shows up as wide flat white rows
    if whiteish.sum() > .1 * max(1, solid.sum()) or (rows > .35).sum() > 12: raise ValueError("matte left a white backdrop behind")
    return Image.fromarray(out.astype(np.uint8), "RGBA")
made = 0
for it in cat:
    if made >= LIMIT: break
    if ONLY and it["slug"] not in ONLY: continue
    if it["slug"] in idx and not ONLY: continue
    prompt = f"ONE single iconic object: {HINTS[it['slug']]}" if it["slug"] in HINTS else SUBJECT[it["type"]].format(n=it["name"], p=it["park"])
    im = None
    for attempt in range(3 if not OPENAI else 1):
        try: im = openai_image(prompt) if OPENAI else gemini_matte(prompt); break
        except Exception as e: print("retry" if attempt < 2 else "skip", it["name"], e); time.sleep(2)
    if im is None: continue
    bbox = im.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()
    if bbox:                                                          # centre the object with even breathing room
        im = im.crop(bbox); side = int(max(im.size) / .78); canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        canvas.paste(im, ((side - im.width) // 2, (side - im.height) // 2)); im = canvas
    im = im.resize((512, 512), Image.LANCZOS)
    fn = it["slug"] + ".webp"; im.save("art/" + fn, "WEBP", quality=86, method=6)
    idx[it["slug"]] = fn; made += 1; print("made", it["name"], "via", "openai" if OPENAI else "gemini-matte")
    json.dump(idx, open("art/index.json", "w"), indent=0)
print(f"{made} new images, {len(idx)}/{len(cat)} total")
