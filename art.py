#!/usr/bin/env python3
"""Art inbox: drop Ducky's paintings in art-inbox/, run  python3 art.py  and they go live.

    python3 art.py          convert everything in art-inbox/ and register it
    python3 art.py --list   show what the site knows about

It turns Ducky's white-background paintings into soft transparent web art (or,
for main paintings, a web-sized JPEG), puts them in static/, and writes a small
list (static/art-manifest.json) that seasons.py reads. You never edit code.
After it runs:  python3 build.py && git add -A && git commit -m "New art" && git push

Name the files like this (capitals, dashes and spaces don't matter):

    main-winter-mossy-stump.png       a main painting, square (1800 x 1800). Season word
                                      optional: winter spring summer fall christmas
                                      thanksgiving easter july. No season = all year.
    scene-thanksgiving-pie-window.png a big torn-edge scene. Collection word optional
                                      (same words, plus evergreen). No word = evergreen.
    visitor-winter-fox.png            a little animal or insect for the season.
    corner-winter-home.png            a photo corner. Last word = home, reflections,
                                      exploring or about. A number after it (-2) adds
                                      another choice for that page type.

Ducky's own corner names work too:  Winter-Home.png, Autumn-About.png,
Good-Friday-Holy-Saturday-Reflections.png ... (files in an "Overlay" folder are
skipped; the "White" ones are used).
Ducky's catalog folders work as they are: unzip his Web folder (paintings/, dividers/,
catalog.json) into art-inbox/ and run this. Paintings become scenes named by collection,
dividers go between sections of long pages, his titles become picture descriptions for screen
readers, and his story order is kept. His "originals" folders are ignored. Extras you can drop
in by hand:   divider-spring-tulips.png   (a divider; collection word as for scenes).
Things on a scene day: scenes with numbers in the name ("01-", "02-") for
Thanksgiving, July and Christmas are shown in number order as the days go by.
"""
import json, os, re, shutil, sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image
except ImportError:
    sys.exit("This needs two helpers. Run:  python3 -m pip install pillow numpy   then try again.")

ROOT = Path(".")
INBOX, DONE, STATIC = ROOT / "art-inbox", ROOT / "art-done", ROOT / "static"
MANIFEST = STATIC / "art-manifest.json"

SEASONS = {"winter", "spring", "summer", "fall", "christmas", "thanksgiving", "easter",
           "july", "holy", "easter-dawn"}
ALIASES = {"autumn": "fall", "good-friday-holy-saturday": "holy", "good-friday": "holy",
           "holy-saturday": "holy", "july-1-7": "july", "july-4": "july",
           "independence-day": "july", "advent": "christmas", "easter-morning": "easter-dawn"}
PAGES = ("home", "reflections", "exploring", "about")
# Ducky's catalog folders -> our collections
D_PAINT = {"winter": "winter", "spring": "spring", "summer": "summer", "autumn": "fall",
           "july-1-7": "july", "thanksgiving": "thanksgiving", "christmas": "christmas",
           "advent-and-epiphany": "advent", "palm-sunday": "holy", "gethsemane": "holy",
           "good-friday": "holy", "holy-saturday": "holy", "resurrection-morning": "easter",
           "gospel-scenes": "gospel", "what-remains": "evergreen", "scripture-landscapes": "evergreen",
           "moments-in-scripture": "evergreen", "at-home": "evergreen"}
D_SLUG = {"the-road-to-emmaus": "easter", "breakfast-on-the-shore": "easter",      # after the resurrection
          "the-little-recording-closet": "pin",                                     # only where a page asks
          "lilacs-after-the-storm": "spring"}
D_DIV = {"winter": "winter", "early-spring": "early-spring", "spring": "spring", "summer": "summer",
         "july-1-7": "july", "autumn": "fall", "thanksgiving": "thanksgiving", "christmas": "christmas",
         "scripture": "scripture", "good-friday-and-holy-saturday": "holy",
         "resurrection-morning": "dawn", "easter": "easter", "woodland": "woodland"}
DIV_WORDS = {"winter", "early-spring", "spring", "summer", "july", "fall", "thanksgiving", "christmas",
             "scripture", "holy", "dawn", "easter", "woodland"}
SCENE_WORDS = SEASONS | {"evergreen", "advent", "gospel", "pin"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}


# ---------- reading the file name ----------
def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def canon(s):
    s = slug(s)
    return ALIASES.get(s, s)


def take_collection(rest, allowed):
    """Peel a leading collection word off 'winter-mossy-stump' -> ('winter', 'mossy-stump')."""
    for n in (3, 2, 1):
        words = rest.split("-")
        if len(words) >= n:
            cand = canon("-".join(words[:n]))
            if cand in allowed:
                return cand, "-".join(words[n:])
    return None, rest


def ducky_parts(path):
    """('paintings' or 'dividers', subfolder, slug) when the file sits in Ducky's catalog layout."""
    parts = [x.lower() for x in path.parts]
    for i, x in enumerate(parts):
        if x in ("paintings", "dividers") and len(parts) - i >= 3:
            return x, slug(parts[i + 1]), slug(path.stem)
    return None


def catalog_key(path):
    """'paintings/winter/x.webp': how Ducky's catalog.json names the file."""
    parts = [x.lower() for x in path.parts]
    for i, x in enumerate(parts):
        if x in ("paintings", "dividers") and len(parts) - i >= 3:
            return "/".join(parts[i:])
    return ""


def classify(path):
    """(kind, key, info) or None if the name is not understood."""
    dp = ducky_parts(path)
    if dp:
        folder, sub, sl = dp
        if folder == "dividers":
            coll = D_DIV.get(sub)
            return ("divider", f"divider-{coll}-{sl}", coll) if coll else None
        coll = D_SLUG.get(sl) or D_PAINT.get(sub)
        return ("scene", f"scene-{coll}-{sl}", coll) if coll else None
    name = slug(re.sub(r"\(\d+\)|copy", "", path.stem, flags=re.I))
    words = name.split("-")
    num = ""
    if words and words[-1].isdigit() and len(words) > 1:
        num, words = words[-1], words[:-1]
    base = "-".join(words)

    for page in PAGES:                                  # corners: "<set>-<page>" or "corner-<set>-<page>"
        if words and words[-1] == page:
            head = "-".join(words[:-1])
            head = re.sub(r"^corner-", "", head)
            cs = canon(head)
            if cs in SEASONS:
                key = f"corner-{cs}-{page}" + (f"-{num}" if num else "")
                return "corner", key, cs
            return None
    kind = words[0] if words else ""
    rest = "-".join(words[1:])
    tail = f"-{num}" if num else ""
    if kind == "visitor":
        coll, more = take_collection(rest, {"winter", "spring", "summer", "fall"})
        if coll and more:
            return "visitor", f"visitor-{coll}-{more}{tail}", coll
        return None
    if kind == "divider":
        coll, more = take_collection(rest, DIV_WORDS | {"autumn"})
        coll = "fall" if coll == "autumn" else coll
        if coll and more:
            return "divider", f"divider-{coll}-{more}{tail}", coll
        return None
    if kind == "scene":
        coll, more = take_collection(rest, SCENE_WORDS)
        coll = coll or "evergreen"
        more = more or "scene"
        return "scene", f"scene-{coll}-{more}{tail}", coll
    if kind == "main":
        coll, more = take_collection(rest, SEASONS)
        more = more or rest or "painting"
        nm = f"hero-{coll}-{more}{tail}" if coll else f"hero-{more}{tail}"
        return "main", nm, coll or "all year"
    return None


# ---------- turning the picture into web art ----------
def to_alpha(im):
    """White paper to see-through, keeping the watercolor colors (color-to-alpha)."""
    a = np.asarray(im.convert("RGB")).astype(float)
    m = a.min(2)
    alpha = 1 - m / 255.0
    alpha = np.where(alpha < 0.03, 0, alpha)
    safe = np.maximum(alpha, 1e-3)[..., None]
    rgb = np.clip((a - m[..., None]) / (255 * safe), 0, 1) * 255
    rgb = np.where(alpha[..., None] > 0, rgb, 0)
    return Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8), "RGBA")


def cut(im, pad, width, keep_origin=False):
    a = np.asarray(im.convert("RGB"))
    ys, xs = np.where(a.min(2) < 245)
    if not len(xs):
        raise ValueError("the picture looks blank")
    x0 = 0 if keep_origin else max(xs.min() - pad, 0)
    y0 = 0 if keep_origin else max(ys.min() - pad, 0)
    im = im.convert("RGB").crop((x0, y0, min(xs.max() + pad, im.width), min(ys.max() + pad, im.height)))
    s = min(1.0, width / im.width)
    return im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)


def has_real_alpha(im):
    if im.mode != "RGBA":
        return False
    return np.asarray(im)[..., 3].min() < 250


def convert(path, kind, key):
    im = Image.open(path)
    if kind == "main":
        im = im.convert("RGB")
        if max(im.size) > 1800:
            s = 1800 / max(im.size)
            im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        out = STATIC / f"{key}.jpg"
        im.save(out, "JPEG", quality=86, optimize=True, progressive=True)
        return out, im.size
    width = {"corner": 420, "scene": 900, "visitor": 420, "divider": 1200}[kind]
    q = {"corner": 80, "scene": 62, "visitor": 80, "divider": 72}[kind]
    out = STATIC / f"decor-{key}.webp"
    if path.suffix.lower() == ".webp" and im.width <= width and has_real_alpha(im):
        shutil.copyfile(path, out)                       # already web-ready: keep Ducky's file as it is
        return out, im.size
    if has_real_alpha(im):
        a = np.asarray(im)[..., 3]
        ys, xs = np.where(a > 8)
        im = im.crop((0 if kind == "corner" else max(xs.min() - 8, 0), 0 if kind == "corner" else max(ys.min() - 8, 0),
                      min(xs.max() + 8, im.width), min(ys.max() + 8, im.height)))
        s = min(1.0, width / im.width)
        web = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    else:
        web = to_alpha(cut(im, 16 if kind == "scene" else 10, width, keep_origin=(kind == "corner")))
    web.save(out, "WEBP", quality=q, method=6, alpha_quality=85)
    return out, web.size


# ---------- housekeeping ----------
def load_manifest():
    try:
        return json.loads(MANIFEST.read_text())
    except Exception:
        return {}


def load_catalog():
    """Ducky's catalog.json (anywhere in the inbox): 'paintings/winter/x.webp' -> (title, order)."""
    info = {}
    for c in INBOX.rglob("catalog.json"):
        try:
            rows = json.loads(c.read_text(encoding="utf-8"))
        except Exception:
            continue
        for i, row in enumerate(rows if isinstance(rows, list) else []):
            web = str(row.get("web", "")).lower().replace("\\", "/")
            if web:
                info[web] = (str(row.get("title", "")).strip(), i + 1)
    return info


def ensure_gitignore():
    gi = ROOT / ".gitignore"
    have = gi.read_text() if gi.exists() else ""
    add = [l for l in ("art-inbox/", "art-done/") if l not in have.split()]
    if add:
        gi.write_text(have + ("" if have.endswith("\n") or not have else "\n") + "\n".join(add) + "\n")


def listing():
    mf = load_manifest()
    groups = {}
    for k in sorted(mf):
        groups.setdefault(k.split("-")[0], []).append(k)
    heroes = sorted(p.name for p in STATIC.glob("hero*.jpg"))
    print(f"Main paintings: {len(heroes)}  ({', '.join(heroes) or 'none'})")
    for g in ("scene", "divider", "corner", "visitor"):
        print(f"{g.capitalize()}s from the inbox: {len(groups.get(g, []))}")
        for k in groups.get(g, []):
            print("   ", k)


def main():
    if not (ROOT / "build.py").exists() or not STATIC.is_dir():
        sys.exit("Run this from the wandering folder (where build.py lives).")
    if "--list" in sys.argv:
        return listing()
    INBOX.mkdir(exist_ok=True)
    DONE.mkdir(exist_ok=True)
    ensure_gitignore()
    allimgs = [p for p in sorted(INBOX.rglob("*")) if p.is_file() and p.suffix.lower() in IMG_EXT
               and not p.name.startswith(".") and "__MACOSX" not in p.parts]
    ignore = ("overlay", "originals")                     # Ducky's see-through "Overlay" and full-size "originals"
    files = [p for p in allimgs if not any(x.lower() in ignore for x in p.parts)]
    ignored = len(allimgs) - len(files)
    catalog = load_catalog()
    if not files:
        print("The art inbox is empty. Drop Ducky's pictures into art-inbox/ and run this again.")
        return
    mf, done, skipped = load_manifest(), [], []
    for p in files:
        hit = classify(p)
        if not hit:
            skipped.append(p)
            continue
        kind, key, info = hit
        try:
            out, size = convert(p, kind, key)
        except Exception as e:                                       # one bad file never stops the rest
            print(f"  Could not convert {p.name}: {e}")
            skipped.append(p)
            continue
        if kind != "main":
            mf[key] = list(size)
            title, order = catalog.get(catalog_key(p), ("", 0))
            if title:
                mf[key] += [title, order]
        done.append((kind, key, info, out))
        dest = DONE / p.relative_to(INBOX)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            dest.unlink()
        shutil.move(str(p), str(dest))
        print(f"  {kind:8s} {p.name}  ->  {out.name}")
    MANIFEST.write_text(json.dumps(mf, indent=0, sort_keys=True))
    for extra in list(INBOX.rglob("*")):                       # Ducky's catalog, readme and index page have done their job
        if (extra.is_file() and extra.name.lower() in ("catalog.json", "readme.md", "index.html", ".ds_store")
                and not any(x.lower() == "originals" for x in extra.parts)):
            dest = DONE / extra.relative_to(INBOX)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest.unlink()
            shutil.move(str(extra), str(dest))
    for d in sorted((p for p in INBOX.rglob("*") if p.is_dir()), reverse=True):
        try:
            d.rmdir()                                                # tidy emptied folders
        except OSError:
            pass
    print(f"\nAdded {len(done)} picture(s).")
    if ignored:
        print(f"Ignored {ignored} picture(s) in 'originals' or 'Overlay' folders (not needed; delete that folder any time).")
    if skipped:
        print(f"Left {len(skipped)} in art-inbox/ because I couldn't tell what they were:")
        for p in skipped:
            print("   ", p.relative_to(INBOX))
        print("Rename them like  scene-thanksgiving-pie-window.png  (see the top of art.py), then run again.")
    if done:
        print('\nNext:  python3 build.py && git add -A && git commit -m "New art" && git push')


if __name__ == "__main__":
    main()
