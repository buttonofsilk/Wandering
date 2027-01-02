#!/usr/bin/env python3
"""Build a vertical social-media video from a reflection.

    python3 make_social.py reflections/2026-09-07-isaiah-3-1-15.md

Reads title, scripture and tagline from the reflection's front matter, picks a
random photo from photos-web/, renders a 1080x1920 still, and marries it to the
reflection's audio with ffmpeg. Output lands in social/.
"""
import os, re, sys, html, random, subprocess, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageOps

ROOT   = Path(__file__).parent
PHOTOS = ROOT / "photos-web"
OUT    = ROOT / "social"
HERO   = ROOT / "static" / "hero.jpg"
# Daily mp3s live in iCloud; the folder name has a trailing space, so glob for it.
_ic = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Button of Silk Build"
_hits = sorted(_ic.glob("Daily Reflections*")) if _ic.exists() else []
AUDIO_LOCAL = _hits[0] if _hits else (ROOT / "audio")

GREEN=(26,45,29); SAGE=(61,107,128); TAN=(232,230,223); PAPERTONE=(249,246,238)
FOREST=(0.06,0.20,0.94,0.60)
BOOK  =(0.02,0.73,0.98,0.97)
WASH  =0.25
SIZE  =(1080,1920)
SITE  ="buttonofsilk.org"
SAFE_BOTTOM=0.80      # phone apps cover roughly the bottom fifth; keep the address above this line
NOTICE=("Scripture quotations taken from the (NASB\u00ae) New American Standard Bible\u00ae, "
        "Copyright \u00a9 1960, 1971, 1977, 1995 by The Lockman Foundation. "
        "Used by permission. All rights reserved. www.Lockman.org")
CREDIT="\u00a9 Hope A Little"   # quiet ownership mark on the photo itself
MIN_EDGE=1080          # photos smaller than this look soft blown up to fill the frame
USED   ="photos-used.txt"   # shuffle bag: no photo repeats until every one has had a turn

def _font(name, size):
    for p in (f"/System/Library/Fonts/Supplemental/{name}",
              f"/Library/Fonts/{name}",
              f"/usr/share/fonts/truetype/google-fonts/{name}"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise SystemExit(f"Font not found: {name}")

def serif(s):  return _font("Georgia.ttf", s)
def italic(s): return _font("Georgia Italic.ttf", s)

# ---- front matter ---------------------------------------------------------
def parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        raise SystemExit(f"No front matter in {path.name}")
    meta, lines = {}, m.group(1).split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or ":" not in line:
            i += 1; continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v == "|":                       # block scalar: swallow indented lines
            block, i = [], i + 1
            while i < len(lines) and (not lines[i].strip() or lines[i].startswith("  ")):
                block.append(lines[i][2:] if lines[i].startswith("  ") else "")
                i += 1
            meta[k] = "\n".join(block).strip()
            continue
        meta[k] = v
        i += 1
    meta["body"] = m.group(2).strip()
    return meta

# ---- frame ----------------------------------------------------------------
def washed(region, W, H, wash=WASH):
    base = Image.new("RGB", (W, max(H,1)), PAPERTONE)
    if H <= 0: return base
    s = max(W/region.width, H/region.height)
    r = region.resize((max(1,int(region.width*s)), max(1,int(region.height*s))), Image.LANCZOS)
    ox = (r.width - W)//2; oy = r.height - H
    r = r.crop((ox, oy, ox+W, oy+H))
    r = ImageEnhance.Color(r).enhance(0.55)
    r = Image.blend(r, Image.new("RGB", (W,H), (214,196,160)), 0.12)
    return Image.blend(base, r, wash)

def wrap(d, text, font, maxw):
    out, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= maxw: cur = t
        else:
            if cur: out.append(cur)
            cur = w
    if cur: out.append(cur)
    return out

def draw_lines(d, cx, y, lines, font, fill, lh):
    for l in lines:
        d.text((cx, y), l, font=font, fill=fill, anchor="ma"); y += lh
    return y

def credit(base, px, py, pw, ph, W):
    """Quiet ownership mark in the photo's lower-right corner.

    Drawn on a transparent layer so the white can sit at low opacity over a
    soft dark shadow — that combination stays legible on bright sky and on
    dark forest without ever reading as loud.
    """
    f = italic(max(11, int(W*0.019)))
    pad = int(W*0.022)
    x, y = px + pw - pad, py + ph - pad
    layer = Image.new("RGBA", base.size, (0,0,0,0))
    dl = ImageDraw.Draw(layer)
    for ox, oy in ((1,1),(2,2)):
        dl.text((x+ox, y+oy), CREDIT, font=f, fill=(0,0,0,70), anchor="rs")
    dl.text((x, y), CREDIT, font=f, fill=(255,255,255,105), anchor="rs")
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")

def render_still(photo_path, title, tagline, scripture, out_path, hero=HERO):
    W, H = SIZE
    base = Image.new("RGB", (W,H), PAPERTONE)
    d = ImageDraw.Draw(base)
    m = int(W*0.085); mw = W - 2*m
    ts, gs, ss, ws = int(W*0.066), int(W*0.045), int(W*0.030), int(W*0.028)
    ft, fg, fs, fw = serif(ts), italic(gs), italic(ss), italic(ws)
    lht, lhg = int(ts*1.26), int(gs*1.5)
    tl = wrap(d, title, ft, mw)
    gl = wrap(d, tagline, fg, mw) if tagline else []
    ns = max(11, int(W*0.0165)); fn = italic(ns); lhn = int(ns*1.42)
    nl = wrap(d, NOTICE, fn, mw)

    top_pad = int(H*0.092)   # phone apps cover the very top (clock, username, audio, search icon)
    head_h  = ss + int(ss*0.95) + len(tl)*lht + (int(ts*0.30) + len(gl)*lhg if gl else 0)
    # the address sits right under the photo, above the strip that phone UI covers
    n_top   = H - int(H*0.026) - len(nl)*lhn
    gap     = int(H*0.034)
    us      = int(W*0.040)
    fu      = serif(us)
    pill_h  = int(us*1.75)
    pill_px = int(us*0.90)
    overlap = int(pill_h*0.40)     # the address sits on the photo's bottom edge like a label
    avail   = int(H*SAFE_BOTTOM) - (pill_h - overlap) - (top_pad + head_h + gap)

    art = str(photo_path).lower().endswith(".webp")        # a watercolor painting with see-through torn edges
    ph = Image.open(photo_path).convert("RGBA") if art else ImageOps.exif_transpose(Image.open(photo_path)).convert("RGB")
    landscape = ph.width >= ph.height
    inset = int(W*0.03) if art else (0 if landscape else int(W*0.045))
    pw = W - 2*inset; phh = int(ph.height * pw / ph.width)
    if phh > avail:
        phh = avail; pw = int(ph.width * avail / ph.height)
    ph = ph.resize((max(1,pw), max(1,phh)), Image.LANCZOS)

    py = top_pad + head_h + gap + (avail - phh)//2
    photo_bottom = py + phh
    pill_y = photo_bottom - overlap

    h = Image.open(hero).convert("RGB"); HW, HH = h.size
    forest = h.crop((int(FOREST[0]*HW), int(FOREST[1]*HH), int(FOREST[2]*HW), int(FOREST[3]*HH)))
    book   = h.crop((int(BOOK[0]*HW),   int(BOOK[1]*HH),   int(BOOK[2]*HW),   int(BOOK[3]*HH)))
    base.paste(washed(forest, W, py), (0,0))
    base.paste(washed(book,   W, H - photo_bottom), (0, photo_bottom))

    d = ImageDraw.Draw(base)
    y = top_pad
    d.text((W//2, y), scripture.upper(), font=fs, fill=SAGE, anchor="ma"); y += ss + int(ss*0.95)
    y = draw_lines(d, W//2, y, tl, ft, GREEN, lht)
    if gl:
        y += int(ts*0.30); draw_lines(d, W//2, y, gl, fg, SAGE, lhg)

    if art:
        base.paste(ph, ((W-pw)//2, py), ph)
    else:
        base.paste(ph, ((W-pw)//2, py))
        if inset:
            d.rectangle([(W-pw)//2, py, (W-pw)//2+pw-1, py+phh-1], outline=TAN, width=2)
        base.paste(credit(base, (W-pw)//2, py, pw, phh, W), (0,0))
    tw = d.textlength(SITE, font=fu)
    pw2 = int(tw + 2*pill_px); x0 = (W - pw2)//2
    d.rounded_rectangle([x0, pill_y, x0+pw2, pill_y+pill_h], radius=pill_h//2,
                        fill=(251,249,242), outline=SAGE, width=2)
    d.text((W//2, pill_y + pill_h//2), SITE, font=fu, fill=GREEN, anchor="mm")
    draw_lines(d, W//2, n_top, nl, fn, SAGE, lhn)
    base.save(out_path, quality=94)
    return out_path

# ---- video ----------------------------------------------------------------
def make_video(still, audio, out_path):
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found on PATH")
    subprocess.run([
        "ffmpeg","-y","-loop","1","-i",str(still),"-i",str(audio),
        "-c:v","libx264","-tune","stillimage","-preset","medium","-crf","23",
        "-r","30","-g","300","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","128k","-shortest",str(out_path)
    ], check=True, capture_output=True)
    return out_path

# ---- main -----------------------------------------------------------------
def main():
    args = [a for a in sys.argv[1:]]
    audio_override = None
    if "--audio" in args:
        i = args.index("--audio"); audio_override = Path(args[i+1]); del args[i:i+2]
    if not args:
        raise SystemExit(__doc__)
    src = Path(args[0])
    if not src.exists(): raise SystemExit(f"No such file: {src}")
    meta = parse(src)
    for req in ("title","scripture"):
        if req not in meta: raise SystemExit(f"{src.name} is missing '{req}'")
    tagline = meta.get("tagline","").strip()
    if not tagline:
        print(f"note: {src.name} has no tagline: — rendering title only")

    cands = sorted(p for p in PHOTOS.iterdir()
                   if p.suffix.lower() in (".jpg",".jpeg",".png"))
    if not cands: raise SystemExit(f"No photos in {PHOTOS}")
    pics, small = [], 0
    for c in cands:
        try:
            with Image.open(c) as im:
                w, h = ImageOps.exif_transpose(im).size
        except Exception:
            continue
        if min(w, h) >= MIN_EDGE: pics.append(c)
        else: small += 1
    if not pics:
        raise SystemExit(f"No photos at least {MIN_EDGE}px on the short edge in {PHOTOS}")
    if small:
        print(f"skipping {small} photo(s) under {MIN_EDGE}px — too small to look sharp")

    # Season paintings join the photos. A reflection with a  scene:  line uses that painting,
    # and a big day (Good Friday, Easter, Christmas Eve, Epiphany) uses its own painting.
    must, art = None, []
    try:
        import datetime, zlib
        sys.path.insert(0, str(ROOT))
        import seasons
        try:
            rd = datetime.date.fromisoformat(str(meta.get("date", ""))[:10])
        except ValueError:
            rd = seasons.today()
        must, art = seasons.social_choice(rd, zlib.crc32(meta["title"].encode("utf-8")), meta.get("scene"))
        if meta.get("scene") and not seasons.find_scene(meta["scene"]):
            print(f"note: scene '{meta['scene']}' was not found, so a photo is used (python3 art.py --list shows what exists)")
    except Exception as e:
        print(f"note: season paintings skipped ({e})")
    STATIC = ROOT / "static"
    paint = {f"painting:{k}": STATIC / f"decor-{k}.webp" for k in art if (STATIC / f"decor-{k}.webp").exists()}
    if must and not (STATIC / f"decor-{must}.webp").exists():
        must = None

    if must:
        photo = STATIC / f"decor-{must}.webp"
        print(f"painting: {must} (this reflection's own)")
    else:
        # Shuffle bag: draw only from pictures not yet used this cycle. When the bag
        # empties, start a fresh cycle so every photo (and in-season painting) gets one turn.
        bagfile = ROOT / USED
        used = set()
        if bagfile.exists():
            used = {l.strip() for l in bagfile.read_text(encoding="utf-8").splitlines() if l.strip()}
        allc = {p.name: p for p in pics}
        allc.update(paint)
        used &= set(allc)                    # forget pictures that have since been removed or gone out of season
        remaining = [n for n in allc if n not in used]
        if not remaining:
            print(f"all {len(allc)} pictures used — starting a fresh cycle")
            used, remaining = set(), list(allc)
        pick = random.choice(sorted(remaining))
        photo = allc[pick]
        used.add(pick)
        bagfile.write_text("\n".join(sorted(used)) + "\n", encoding="utf-8")
        print(f"picture {len(used)} of {len(allc)} this cycle" + (" (a painting)" if pick in paint else ""))

    OUT.mkdir(exist_ok=True)
    stem  = src.stem
    still = OUT / f"{stem}.jpg"
    render_still(photo, meta["title"], tagline, meta["scripture"], still)
    print(f"still : {still}   (photo: {photo.name})")

    audio = audio_override
    if audio is None and meta.get("audio"):
        cand = AUDIO_LOCAL / meta["audio"]
        if cand.exists(): audio = cand
    if audio is None:
        want = meta.get("audio","(no audio: field)")
        stub = AUDIO_LOCAL / f".{want}.icloud"
        if stub.exists():
            print(f"{want} is in iCloud but not downloaded. Open it once in Finder, then rerun.")
        else:
            print(f"no audio found — still only. Looked for {want} in {AUDIO_LOCAL}")
        return
    video = OUT / f"{stem}.mp4"
    make_video(still, audio, video)
    mb = video.stat().st_size/1e6
    print(f"video : {video}   ({mb:.1f} MB)")

if __name__ == "__main__":
    main()
