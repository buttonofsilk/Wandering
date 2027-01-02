#!/usr/bin/env python3
"""Steady home page, steady reflections, smaller pictures, the cats on Your guide.

Run from the wandering folder:  python3 patch_steady_home.py     (safe to run twice)
This replaces seasons.py with the latest version. It already includes the portrait-picture
and hanging-corner fixes, so patch_portrait_scenes.py and patch_corner_gravity.py are not needed
(fine if you already ran them).

  - Home page and reflection pages keep the open-Bible-and-forest painting, with the seasonal
    corners. Story weeks (Advent, Thanksgiving's last 2-3 weeks, July 1-7, the first 3 weeks of
    Easter) and holidays show a painting instead.
  - Nativity is back for Dec 24 to Jan 6. Crosses and the empty tomb are back on Good Friday and
    Easter for every page. Palm Sunday, Maundy Thursday and Holy Saturday keep Ducky's paintings.
  - Painted pictures on strip pages are about two-thirds the old size.
  - The Reflections list page is steady too, like the reflections themselves.
  - Your guide: the two cats at the open door, all year. The About pages stay steady.
  - Corners sit on the picture's corners like a frame (half on, half off).
  - The Exploring page's picture changes with the weeks and seasons.
  - Hanging corners (star, bulbs, grapes, flag) stay right-side up.
"""
from pathlib import Path

SEASONS = r'''"""Seasonal decorations for Button of Silk.

One calendar, one place to edit. build.py calls decor(...) for every page and
gets back three strings: extra CSS, a band (under the header) and a foot piece
(above the footer). Nothing here ever runs on quick-exit pages.

Rules Hope set:
  - small, at the edges, never over reading text, no animation
  - Advent through Epiphany is Christmas; Lent is not observed; Good Friday and Holy Saturday are plain
  - Easter Sunday through Pentecost: little hidden eggs
  - the purple accent changes with the season
  - July 1-7: flags are welcome (her decision)

The year (see vine_set): winter ivy (Advent until Easter), Easter
(Easter..Pentecost), summer (Pentecost..Aug), fall (Sep..), Thanksgiving week.
Each season has a painted vine behind the home-page signs (desktop + phone) and
a pair of photo-corner pieces on the hero/strip image.

To add a season later: drop its art into static/ as decor-NAME.webp, add the
sizes to ART below, and add a rule to vine_set().
"""
import html, json, os, re, sys, zlib
from pathlib import Path
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TIMEZONE = "America/Denver"

# name -> (width, height) in pixels of static/decor-<name>.jpg
ART = {
    "holly-bough": (1200, 230),
    "holly-sprig": (360, 262),
    "lights-garland": (1200, 149),
    "nativity": (1100, 743),
    "poinsettia-divider": (900, 243),
    "vine-winter": (2000, 249),
    "ivy-frosted-arc": (540, 237),
    "ivy-winterberry": (540, 183),
    "ivy-blue-spruce": (540, 163),
    "egg-peach-blossom": (480, 261),
    "egg-lavender": (480, 409),
    "egg-forget-me-not-blue": (404, 480),
    "egg-spring-green": (480, 463),
    "egg-wild-rose": (480, 352),
    "egg-buttercup-yellow": (373, 480),
    "egg-lupine-purple": (480, 473),
    "egg-golden-maple": (480, 370),
    "egg-robin": (480, 415),
    "egg-hen": (480, 448),
    "vine-easter": (2000, 247),
    "vine-easter-front": (2000, 247),
    "vine-summer": (2000, 247),
    "vine-summer-front": (2000, 247),
    "vine-fall": (2000, 247),
    "vine-fall-front": (2000, 247),
    "vine-thanksgiving": (2000, 247),
    "vine-thanksgiving-front": (2000, 247),
    "pvine-winter": (1000, 556),
    "pvine-easter": (1000, 556),
    "pvine-summer": (1000, 556),
    "pvine-fall": (1000, 556),
    "pvine-thanksgiving": (1000, 556),
    "corner-winter": (420, 376),
    "corner-easter": (420, 375),
    "corner-summer": (420, 375),
    "corner-fall": (420, 383),
    "corner-thanksgiving": (420, 386),
    "band-easter": (1200, 275),
    "garland-easter": (1200, 242),
    "sprig-easter": (360, 137),
    "band-summer": (1200, 256),
    "sprig-summer": (360, 140),
    "band-fall": (1200, 244),
    "garland-fall": (1200, 130),
    "sprig-fall": (360, 144),
    "band-thanksgiving": (1200, 258),
    "garland-thanksgiving": (1200, 230),
    "sprig-thanksgiving": (360, 139),
    "garland-july4": (1200, 129),
    "flag-bouquet": (406, 420),
    "scene-good-friday": (900, 608),
    "scene-resurrection": (900, 598),
    "daylily-buds": (560, 283),
    "daylily-dawn": (560, 286),
    "corner-holy": (420, 425),
    "corner-christmas": (420, 418),
    "visitor-winter-cardinal": (420, 424),
    "visitor-winter-rabbit": (420, 401),
    "visitor-winter-tracks": (420, 445),
    "visitor-spring-butterfly": (420, 466),
    "visitor-spring-ladybug": (420, 360),
    "visitor-spring-robin": (420, 406),
    "visitor-summer-dragonfly": (420, 323),
    "visitor-summer-honeybee": (420, 328),
    "visitor-summer-hummingbird": (420, 374),
    "visitor-fall-chickadee": (420, 376),
    "visitor-fall-chipmunk": (420, 339),
    "visitor-fall-squirrel": (420, 411),
    "chrysalis-emerging": (560, 583),
}
EGGS = [k for k in ART if k.startswith("egg-")]
IVY = ["ivy-frosted-arc", "ivy-winterberry", "ivy-blue-spruce"]

# Seasonal purple accent (meteorological seasons). All pass contrast on cream.
ACCENTS = {"winter": "#5E5A8C", "spring": "#6B4FA3",
           "summer": "#7E46A6", "autumn": "#69445F"}
BASE_ACCENT = "#6B4FA3"


TITLES, ORDER = {}, {}      # picture name -> title (used as alt text), picture name -> story order


def _load_manifest():
    """art.py (the art inbox) lists every picture it adds, with sizes (and, for Ducky's
    catalog, titles and story order), in static/art-manifest.json. Reading it here means
    new art needs no code edits."""
    mf = Path(__file__).resolve().parent / "static" / "art-manifest.json"
    try:
        data = json.loads(mf.read_text(encoding="utf-8"))
    except Exception:
        return
    for k, v in data.items():
        ART[k] = (int(v[0]), int(v[1]))
        if len(v) > 2 and v[2]:
            TITLES[k] = str(v[2])
        if len(v) > 3:
            ORDER[k] = int(v[3])


_load_manifest()

COLLECTIONS = ("easter-dawn", "thanksgiving", "christmas", "evergreen", "summer", "spring",
               "winter", "easter", "july", "holy", "fall", "advent", "gospel", "pin")
NEVER_ROTATE = {"holy", "gospel", "pin"}     # only on their own day, or when a page asks for them


def quiet_day(d):
    """Good Friday and Holy Saturday: no animals, no cheer, just the quiet art."""
    e = easter(d.year)
    return e - timedelta(days=2) <= d < e


def visitors(d):
    """Every visitor picture for the season (new ones join automatically)."""
    s = season_of(d)
    tag = "fall" if s == "autumn" else s
    return sorted(k for k in ART if k.startswith(f"visitor-{tag}-"))


def week_index(d):
    """Counts weeks (Monday to Sunday). Main pictures change once a week."""
    return (d.toordinal() - 1) // 7


def page_key(content, d, is_home=False):
    """A stable number that picks art for one page: its heading text, so every
    page keeps its own pick. The home page is 0 (it follows the week)."""
    if is_home:
        return 0
    m = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.S)
    return zlib.crc32((m.group(1) if m else "").encode("utf-8"))


def _coll_of(rest):
    for c in sorted(COLLECTIONS, key=len, reverse=True):
        if rest.startswith(c + "-"):
            return c
    return None


def _art_tags(d):
    """Which collections are in season today."""
    s = season_of(d)
    cs = corner_set(d)
    tags = {"fall" if s == "autumn" else s, cs, "evergreen"}
    if cs == "christmas":
        tags |= {"advent", "christmas"}
    return tags


def _paintings():
    """(file name, collection or None) for hero.jpg and every hero-*.jpg in static/."""
    here = Path(__file__).resolve().parent / "static"
    out = [("hero.jpg", None)]
    for f in sorted(here.glob("hero-*.jpg")):
        out.append((f.name, _coll_of(f.stem[len("hero-"):] + "-")))
    return out


def _scenes(coll):
    """Big scenes in a collection, in Ducky's story order (anything without an order first)."""
    return sorted((k for k in ART if k.startswith("scene-") and _coll_of(k[len("scene-"):]) == coll),
                  key=lambda k: (ORDER.get(k, 0), k))


def _scene_key(coll, frag):
    """The scene in a collection named ...-frag, or None."""
    for k in _scenes(coll):
        if k == f"scene-{coll}-{frag}":
            return k
    return None


def _named(*pairs):
    return [k for k in (_scene_key(c, f) for c, f in pairs) if k]


def find_scene(slug):
    """Look a scene up by its short name, for the  scene:  line in a reflection or page."""
    s = re.sub(r"[^a-z0-9]+", "-", str(slug).lower()).strip("-")
    s = re.sub(r"^scene-", "", s)
    for k in sorted(ART):
        if not k.startswith("scene-"):
            continue
        rest = k[len("scene-"):]
        c = _coll_of(rest)
        if rest == s or (c and rest[len(c) + 1:] == s):
            return k
    return None


def _alt(k, default="A watercolor scene from Button of Silk"):
    t = TITLES.get(k)
    return html.escape(f"A watercolor painting: {t}" if t else default, quote=True)


def _story(name):
    """The pictures of a told-in-order window, in order."""
    if name == "advent":
        return _named(("advent", "lamp-in-the-window"), ("christmas", "lights-on-the-farmhouse"),
                      ("advent", "shepherds-in-the-fields"), ("christmas", "tabby-by-the-tree"),
                      ("christmas", "christmas-eve-on-main-street")) or _scenes("advent")
    if name == "christmastide":
        return _named(("advent", "mary-and-jesus"), ("christmas", "nativity-on-the-mantel"),
                      ("christmas", "lights-on-the-farmhouse"), ("christmas", "tabby-by-the-tree"))
    if name == "thanksgiving":
        return [k for k in _scenes("thanksgiving") if not k.endswith("-the-morning-after-thanksgiving")]
    if name == "july":
        return [k for k in _scenes("july") if not k.endswith("-fireworks-from-the-dock")]
    if name == "easter":
        return _named(("easter", "linen-in-the-tomb"), ("easter", "daylilies-by-the-open-tomb"),
                      ("easter", "sunrise-over-jerusalem"), ("easter", "the-road-to-emmaus"),
                      ("easter", "breakfast-on-the-shore")) or _scenes("easter")
    return []


def _window(d):
    """(story, first day, last day) when a told-in-order window is open: Advent,
    Christmastide, Thanksgiving month, July 1-7, Easter to Pentecost."""
    y = d.year
    e, tg = easter(y), thanksgiving(y)
    for name, s, t in (("advent", advent_start(y), date(y, 12, 23)),
                       ("christmastide", date(y, 12, 26), date(y + 1, 1, 5)),
                       ("christmastide", date(y - 1, 12, 26), date(y, 1, 5)),
                       ("thanksgiving", max(date(y, 11, 1), tg - timedelta(days=17)), tg),
                       ("july", date(y, 7, 1), date(y, 7, 7)),
                       ("easter", e + timedelta(days=1), e + timedelta(days=21))):
        if s <= d <= t:
            return name, s, t
    return None


def _pinned(d):
    """Days with one fixed picture inside a story: the morning after Thanksgiving, fireworks on the 4th."""
    tg = thanksgiving(d.year)
    if d in (tg + timedelta(days=1), tg + timedelta(days=2)):
        return _scene_key("thanksgiving", "the-morning-after-thanksgiving")
    if d == date(d.year, 7, 4):
        return _scene_key("july", "fireworks-from-the-dock")
    return None


def story_pick(d, key=0, is_home=True):
    """Today's picture in a story that is told as the days pass, or None.
    The home page follows the story day by day; other pages run a step behind
    (one of two, by page) so the same picture is not everywhere at once."""
    pin = _pinned(d)
    if pin:
        return pin
    w = _window(d)
    if not w:
        return None
    name, s, t = w
    names = _story(name)
    if not names:
        return None
    i = min(len(names) - 1, ((d - s).days * len(names)) // ((t - s).days + 1))
    if not is_home:
        i = max(0, i - (key % 2))
    return names[i]


def main_picture(d, key, paintings_only=False, story=True, is_home=False, steady=False):
    """The main picture for a page this week: ("painting", "hero-x.jpg") or ("scene", "scene-x").
    Home and reflection pages follow a story when one is on (Advent, Thanksgiving, July 1-7...).
    Otherwise it is a weekly pick from everything in season: main paintings and big scenes,
    each page offset by its own key, held steady all week. steady=True (home page and
    reflections) keeps the open-Bible-and-forest painting except when a story is on."""
    if story and not paintings_only:
        pick = story_pick(d, key, is_home)
        if pick:
            return "scene", pick
    if steady:
        return "painting", "hero.jpg"
    tags = _art_tags(d)
    pool = [("painting", f) for f, c in _paintings() if c is None or c in tags]
    if not paintings_only:
        pool += [("scene", k) for k in ART if k.startswith("scene-")
                 and _coll_of(k[len("scene-"):]) in tags and _coll_of(k[len("scene-"):]) not in NEVER_ROTATE]
    pool.sort(key=lambda x: x[1])
    return pool[(key + week_index(d)) % len(pool)]


def today():
    """Today in Mountain time. BOS_FAKE_DATE=YYYY-MM-DD is for testing only."""
    fake = os.environ.get("BOS_FAKE_DATE")
    if fake:
        return date.fromisoformat(fake)
    return datetime.now(ZoneInfo(TIMEZONE)).date()


def easter(y):
    """Western Easter Sunday (anonymous Gregorian algorithm)."""
    a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4)
    f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30; i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(y, month, day + 1)


def advent_start(y):
    """First Sunday of Advent = four Sundays before Dec 25."""
    xmas = date(y, 12, 25)
    back = 7 if xmas.weekday() == 6 else xmas.weekday() + 1
    return xmas - timedelta(days=back + 21)


def season_of(d):
    return {12: "winter", 1: "winter", 2: "winter", 3: "spring", 4: "spring",
            5: "spring", 6: "summer", 7: "summer", 8: "summer"}.get(d.month, "autumn")


def in_lent(d):
    """Ash Wednesday through Holy Saturday."""
    e = easter(d.year)
    return e - timedelta(days=46) <= d < e


def ivy_on(d):
    """Frosted ivy: Advent through Easter week (no special Lent)."""
    return vine_set(d) == "winter"


def active_set(d):
    """Which decoration set is on today: 'christmas', 'easter' or None."""
    # Christmas: Advent Sunday through Epiphany (Jan 6)
    if (d.month == 1 and d.day <= 6) or d >= advent_start(d.year):
        return "christmas"
    e = easter(d.year)
    if in_lent(d):
        return None
    if e <= d <= e + timedelta(days=49):         # Easter Sunday .. Pentecost
        return "easter"
    return None


def thanksgiving(y):
    """Fourth Thursday of November (US)."""
    first = date(y, 11, 1)
    return first + timedelta(days=(3 - first.weekday()) % 7 + 21)


def vine_set(d):
    """Which seasonal art set is on: winter, easter, summer, fall, thanksgiving
    or None (only Good Friday and Holy Saturday).

    Lent is not observed specially: the winter ivy simply runs until Easter.
    Good Friday and Holy Saturday are plain; Easter Sunday blooms.
    """
    e = easter(d.year)
    if e - timedelta(days=2) <= d < e:              # Good Friday, Holy Saturday
        return None
    if d < e and d.month in (3, 4):                 # March .. Easter (winter ivy)
        return "winter"
    if active_set(d) == "christmas" or season_of(d) == "winter":
        return "winter"
    if e <= d <= e + timedelta(days=49):            # Easter Sunday .. Pentecost
        return "easter"
    if d.month <= 8:
        return "summer"
    tg = thanksgiving(d.year)
    if tg - timedelta(days=3) <= d <= tg + timedelta(days=2):
        return "thanksgiving"
    return "fall"


def flags_on(d):
    """July 1-7: the flag bouquet joins the summer wildflowers."""
    return d.month == 7 and 1 <= d.day <= 7


def scene_of_day(d, is_home=True, key=0):
    """The one-day paintings that replace the main picture on the home page and on
    reflection pages: Palm Sunday, Maundy Thursday, Good Friday, Holy Saturday, Easter
    morning, the nativity (Dec 24-25), Epiphany (Jan 6). Returns (art name, alt text) or None.
    The home page keeps the long-standing pictures; reflection pages get Ducky's companions
    when they exist. They go at the top of the page, where people on phones actually look."""
    e = easter(d.year)

    def one(k, alt=None):
        return (k, alt or _alt(k)) if k and k in ART else None

    def pool(*keys):
        ks = [k for k in keys if k and k in ART]
        return one(ks[key % len(ks)]) if ks else None

    if d == e - timedelta(days=7):                                   # Palm Sunday
        return one(_scene_key("holy", "palms-on-the-road"))
    if d == e - timedelta(days=3):                                   # Maundy Thursday
        return one(_scene_key("holy", "gethsemane-by-moonlight"))
    if d == e - timedelta(days=2):                                   # Good Friday
        return ("scene-good-friday",
                "Three wooden crosses on a hill at sunset, the crown of thorns resting on a rock in front")
    if d == e - timedelta(days=1):                                   # Holy Saturday: sealed, quiet
        return one(_scene_key("holy", "the-sealed-tomb"))
    if d == e:                                                       # Easter morning
        return ("scene-resurrection",
                "The empty tomb at sunrise, the stone rolled away and wildflowers in bloom")
    if (d.month == 12 and d.day >= 24) or (d.month == 1 and d.day <= 6):   # the nativity, Dec 24 to Jan 6
        return ("nativity", "Mary and Joseph beside the newborn Jesus, wrapped in cloths and lying in a manger")
    return None


def corner_set(d):
    """Which family of photo corners is in season.

    christmas (Advent to Epiphany), holy (Good Friday and Holy Saturday), easter-dawn
    (Easter Sunday), easter (Monday to Pentecost), july (July 1-7), thanksgiving (its week),
    summer, fall, and for the winter months: winter, then spring from March 1 until Good Friday."""
    e = easter(d.year)
    if active_set(d) == "christmas":
        return "christmas"
    if e - timedelta(days=2) <= d < e:
        return "holy"
    if d == e:
        return "easter-dawn"
    if flags_on(d):
        return "july"
    vs = vine_set(d)
    if vs == "winter" and d.month in (3, 4) and d < e:
        return "spring"
    return vs or "winter"


CORNER_FALLBACK = {"easter-dawn": "easter", "july": "summer", "spring": "winter"}

# Corner pictures whose art hangs or stands (a star, bulbs, pinecones, grapes, a mushroom, the flag):
# turned upside down they would defy gravity. These get a mirrored twin at the top right instead of
# the usual turned-around one at the bottom right.
TOP_PAIR = {"corner-christmas-reflections", "corner-christmas-exploring", "corner-christmas-about",
            "corner-july-home", "corner-thanksgiving-exploring", "corner-fall-exploring",
            "corner-fall-about", "corner-winter-reflections", "corner-winter-exploring",
            "corner-winter-about"}


def corner_pool(cs, role):
    """Corner pictures for a season and page type. Reflection pages (and any page without
    a corner of its own) pick from the three lighter designs, so they vary page to page."""
    for c in (cs, CORNER_FALLBACK.get(cs)):
        if not c:
            continue
        def find(r, c=c):
            return sorted(k for k in ART if re.fullmatch(rf"corner-{re.escape(c)}-{r}(-\d+)?", k))
        pool = (find("reflections") + find("exploring") + find("about")) if role == "reflections" else find(role)
        if pool:
            return pool
        if f"corner-{c}" in ART:
            return [f"corner-{c}"]
    return []


def page_role(classes, content, is_home, is_reflection):
    """Which of Ducky's four page types this page is."""
    if is_home:
        return "home"
    if is_reflection:
        return "reflections"
    m = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.S)
    if "on-about" in classes or "on-guide" in classes or (m and m.group(1).startswith("But Why")):
        return "about"
    if "wide" in classes:
        return "exploring"
    return "reflections"


def _img(name, eager=False):
    w, h = ART[name]
    load = 'loading="eager" fetchpriority="low"' if eager else 'loading="lazy"'
    return (f'<img src="/decor-{name}.webp" width="{w}" height="{h}" '
            f'alt="" {load} decoding="async">')


def decor(title, is_home, bodyclass, is_reflection=False, d=None):
    """Returns (css, band_html, foot_html) for one page.

    Reflection pages are where most visitors land (from TikTok, the podcast, the
    newsletter), so they get the full treatment, same as the home page.
    """
    d = d or today()
    is_reflection = bool(is_reflection) and "home" not in (bodyclass or "").split()
    star = is_home or is_reflection
    quick_exit = "quick-exit" in (bodyclass or "")
    which = active_set(d)
    season = "winter" if which == "christmas" else season_of(d)
    css = (f":root{{--lupine:{ACCENTS[season]}}}\n"
           f"body.quick-exit{{--lupine:{BASE_ACCENT}}}\n")
    css += """.decor{margin:0 auto;text-align:center;pointer-events:none;user-select:none}
.decor img{display:block;height:auto;margin:0 auto}
.decor-band{max-width:46rem;margin-top:.1rem;margin-bottom:.6rem}
.decor-band img{width:100%;max-height:7.5rem;object-fit:contain}
.decor-foot{max-width:34rem;margin-top:2.2rem}
.decor-foot img{width:100%;max-width:100%}
.decor-foot.tuft img{max-width:7rem}
.decor-foot.tuft.wide img{max-width:11.5rem}
.decor-foot.big img{max-width:15rem}
.decor-foot.divider img{max-width:26rem}
.decor-egg{max-width:46rem;margin-top:1.6rem;margin-bottom:-.4rem}
.decor-egg img{width:clamp(7rem,30vw,10rem);margin:0}
.decor-egg.left img{margin-right:auto}
.decor-egg.right img{margin-left:auto}
.decor-foot.ivy{max-width:34rem}
.decor-foot.ivy img{max-width:15rem}
.decor .flip{transform:scaleX(-1)}
.pvine-box{position:absolute;left:-12.6%;width:126.8%;top:0;bottom:0;display:grid;
 align-content:center;pointer-events:none;user-select:none}
.pvine{grid-area:1/1;width:100%;height:auto;display:block}
.pvine.back{z-index:0}
.pvine.front{z-index:2}
.signs.has-pvine .vine,.signs.has-pvine .vine-front{display:none}
.pvphone{display:none}
.decor-foot.bouquet{max-width:12rem}
.decor-foot.bouquet img{max-width:11rem}
.frame{position:relative;display:block;isolation:isolate}
.frame-strip{margin:1.5rem 0}
.frame-hero{margin-top:1.5rem}
.home-split .frame-hero{margin-top:0}
.frame>img.hero,.frame>img.strip{margin:0}
body.prose .strip.scene{max-width:21rem;margin-left:auto;margin-right:auto}
.frame .corner{position:absolute;height:50%;width:auto;z-index:2;pointer-events:none;user-select:none}
.frame-strip .corner{height:58%}
.frame .corner.tl{top:0;left:0;transform:translate(-24%,-24%)}
.frame .corner.br{bottom:0;right:0;transform:rotate(180deg) translate(-24%,-24%)}
.frame .corner.tr{top:0;right:0;transform:scaleX(-1) translate(-24%,-24%)}
.exp>img.exp-scene{border:0}
.frame-photo>img{display:block}
@media (min-width:761px){.signs.has-pvine .sign+.sign{padding-left:2.3rem}}
@media (max-width:760px){
 .pvine-box{display:none}
 .signs.has-pvine{margin-left:.55rem;margin-right:.55rem}
 .pvphone{display:block;position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);
  width:122.75%;height:113.51%;max-width:none;object-fit:fill;z-index:0;pointer-events:none;user-select:none}
 .frame-strip .corner{height:64%}
 .decor-band{max-width:none;margin-left:-1.75rem;margin-right:-1.75rem;margin-bottom:.3rem}
 .decor-band img{max-height:none}
 .decor-foot{margin-top:1.6rem}
}
.exp>.frame{display:block}
.exp .frame>img:first-child{width:100%;height:auto;display:block;border:1px solid var(--tan);margin:0}
.frame-photo{max-width:22rem;margin:1.5rem auto}
.frame-photo>img{margin:0 !important;width:100%}
.frame-photo .corner{height:38%}
.decor-mid{max-width:46rem;margin:2.2rem auto 1.2rem}
.decor-mid img{width:6.5rem;max-width:40%}
.decor-mid.divider{max-width:34rem}
.decor-mid.divider img{width:100%;max-width:100%}
.sig-row{display:flex;align-items:flex-end;justify-content:space-between;gap:1rem;margin-top:1.5rem}
.sig-row .signature{margin:0}
.sig-visitor{width:9.5rem;height:auto;flex:none;pointer-events:none;user-select:none}
@media (max-width:760px){.sig-visitor{width:7rem}}
@media print{.decor,.frame .corner{display:none !important}}
"""
    if quick_exit:
        return css, "", ""

    band = foot = ""
    if which == "christmas":
        xmas_day = date(d.year if d.month >= 11 else d.year - 1, 12, 25)
        eve = xmas_day - timedelta(days=1)
        christmastide = d >= eve or (d.month == 1)
        band = ('<div class="decor decor-band" aria-hidden="true">'
                + _img("holly-bough" if star else "lights-garland", eager=True) + '</div>')
        if christmastide and (d >= xmas_day or d.month == 1 or star):
            foot = ('<div class="decor decor-foot divider" aria-hidden="true">'
                    + _img("poinsettia-divider") + '</div>')
        else:
            foot = ('<div class="decor decor-foot tuft" aria-hidden="true">'
                    + _img("holly-sprig") + '</div>')
    elif ivy_on(d) and not is_home:
        h = zlib.crc32((title or "").encode("utf-8"))
        foot = ('<div class="decor decor-foot ivy" aria-hidden="true">'
                + _img(IVY[h % len(IVY)]) + '</div>')
    else:
        vs = vine_set(d)
        e = easter(d.year)
        def _band(name):
            return ('<div class="decor decor-band" aria-hidden="true">' + _img(name, eager=True) + '</div>')
        def _foot(name, kind="tuft wide"):
            return (f'<div class="decor decor-foot {kind}" aria-hidden="true">' + _img(name) + '</div>')
        if e - timedelta(days=2) <= d < e:                    # Good Friday, Holy Saturday
            foot = _foot("daylily-buds", "tuft wide big")     # closed buds, waiting
        elif vs == "easter" and d == e:                       # Easter morning: the bloom opens
            band = _band("band-easter" if star else "garland-easter")
            foot = _foot("daylily-dawn", "tuft wide big")
        elif vs == "easter":
            band = _band("band-easter" if star else "garland-easter")
            h = zlib.crc32((title or "").encode("utf-8"))
            egg = EGGS[h % len(EGGS)]
            side = "left" if (h >> 8) % 2 == 0 else "right"
            foot = (f'<div class="decor decor-egg {side}" aria-hidden="true">'
                    + _img(egg) + '</div>')
        elif vs == "summer":
            if star:
                band = _band("band-summer")
            elif flags_on(d):
                band = _band("garland-july4")
            foot = _foot("flag-bouquet", "bouquet") if flags_on(d) else _foot("sprig-summer")
        elif vs == "fall":
            band = _band("band-fall" if star else "garland-fall")
            foot = _foot("sprig-fall")
        elif vs == "thanksgiving":
            band = _band("band-thanksgiving" if star else "garland-thanksgiving")
            foot = _foot("sprig-thanksgiving")
    if "But Why" in (title or "") and not quiet_day(d):       # the story of the chrysalis
        foot = ('<div class="decor decor-foot tuft wide big" aria-hidden="true">'
                + _img("chrysalis-emerging") + '</div>')
    return css, band, foot


def decorate_home(home, d=None):
    """A painted ivy vine replaces the drawn vine behind the three signs.

    Desktop: a wide vine behind the signs, with four leaves copied in front (a
    leaves-only second image) so it weaves. Phones: one tall vine behind the
    stacked signs (Ducky's placement: 122.75% of the stack width, 113.51% of its
    height). Only Good Friday and Holy Saturday have no art, so the drawn vine shows.
    """
    d = d or today()
    vs = vine_set(d)
    if not vs or home.count('<div class="signs">') != 1 or "has-pvine" in home:
        return home
    w, h = ART[f"vine-{vs}"]
    pw, ph = ART[f"pvine-{vs}"]
    img = (f'<img class="pvine {{cls}}" src="/decor-vine-{vs}{{suffix}}.webp" width="{w}" '
           f'height="{h}" alt="" aria-hidden="true" decoding="async">')
    layers = ('<div class="pvine-box" aria-hidden="true">'
              + img.format(cls="back", suffix="") + img.format(cls="front", suffix="-front")
              + '</div>'
              f'<img class="pvphone" src="/decor-pvine-{vs}.webp" width="{pw}" height="{ph}" '
              'alt="" aria-hidden="true" decoding="async">')
    return home.replace('<div class="signs">', '<div class="signs has-pvine">\n' + layers, 1)


_FRAME_RE = re.compile(r'<img class="(hero|strip)"[^>]*>')


_PHOTO_RE = re.compile(r'<img class="content-photo" src="/chrysalis\.jpg"[^>]*>')
_H2_RE = re.compile(r"<h2[ >]")


def _vis_img(name, cls=""):
    w, h = ART[name]
    c = f' class="{cls}"' if cls else ""
    return (f'<img{c} src="/decor-{name}.webp" width="{w}" height="{h}" alt="" '
            'aria-hidden="true" loading="lazy" decoding="async">')


def _signature(content, classes, d):
    """A seasonal visitor beside the signature on the About-your-guide page."""
    if "on-guide" not in classes or quiet_day(d) or '<p class="signature">' not in content:
        return content
    names = visitors(d)
    if not names:
        return content
    name = names[d.toordinal() % len(names)]
    return re.sub(r'<p class="signature">.*?</p>',
                  lambda m: ('<div class="sig-row">' + _vis_img(name, "sig-visitor")
                             + m.group(0) + '</div>'), content, count=1, flags=re.S)


def _dividers(d):
    """Ducky's dividers that fit today's date (the Passion days get only their closed-bud one;
    the egg divider stays out of them)."""
    def of(*colls):
        return sorted(k for k in ART if any(k.startswith(f"divider-{c}-") for c in colls))
    e = easter(d.year)
    if e - timedelta(days=2) <= d < e:
        return of("holy")
    if d == e:
        return of("dawn", "easter", "spring")
    cs = corner_set(d)
    if e < d <= e + timedelta(days=49):
        got = of("easter", "spring")
    elif cs == "christmas":
        got = of("christmas")
    elif cs == "july":
        got = of("july", "summer")
    elif cs == "thanksgiving":
        got = of("thanksgiving")
    elif cs == "summer":
        got = of("summer", "woodland")
    elif cs == "fall":
        got = of("fall", "woodland")
    elif cs == "spring":
        got = of("early-spring")
    else:
        got = of("winter")
    return got + of("scripture")


def _mid_dividers(content, classes, is_home, is_reflection, d):
    """Long pages (the reconciled-to-God page) get a painted divider (or, without those,
    a small visitor) between big sections."""
    if ("prose" not in classes or is_home or is_reflection
            or "quick-exit" in classes or "list-cols" in classes or len(content) < 9000):
        return content
    divs = _dividers(d)
    if quiet_day(d) and not divs:
        return content
    pos = [m.start() for m in _H2_RE.finditer(content)]
    if len(pos) < 4:
        return content
    vs = divs or visitors(d)
    if not vs:
        return content
    cls = "decor decor-mid divider" if divs else "decor decor-mid"
    out, last = [], 0
    slots = pos[2::2][:3]
    if divs:
        slots = slots[:max(1, min(3, len(divs)))]      # never the same divider twice on a page
    for n, at in enumerate(slots):
        out.append(content[last:at])
        out.append(f'<div class="{cls}" aria-hidden="true">'
                   + _vis_img(vs[(d.toordinal() + n) % len(vs)]) + '</div>')
        last = at
    out.append(content[last:])
    return "".join(out)


_EXP_RE = re.compile(r'<img src="/hero\.jpg" alt="[^"]*">')


def _as_scene(content, name, alt):
    sw, sh = ART[name]
    def sub(m):
        tall = "max-width:22rem;" if sh > sw * 1.1 else ""          # a portrait picture stays a sensible size
        return (f'<img class="{m.group(1)} scene" src="/decor-{name}.webp" width="{sw}" '
                f'height="{sh}" alt="{alt}" style="{tall}aspect-ratio:{sw}/{sh};object-fit:contain;height:auto">')
    return _FRAME_RE.sub(sub, content)


def _as_painting(content, fname):
    if fname == "hero.jpg":
        return content
    def sub(m):
        s = m.group(0)
        if 'src="/hero.jpg"' not in s:
            return s
        s = s.replace('src="/hero.jpg"', f'src="/{fname}"')
        return re.sub(r'alt="[^"]*"', 'alt="A watercolor painting of Scripture and the outdoors"', s, 1)
    return _EXP_RE.sub(sub, _FRAME_RE.sub(sub, content))


_PIN_RE = re.compile(r"<!--scene:([^>]*?)-->")


def frame(content, bodyclass="", is_home=False, is_reflection=False, d=None):
    """Dress a page's pictures for the season.

    - the main picture changes weekly: a painting or a big scene from whatever is in season
      (home and reflection pages follow a story when one is on: Advent, Thanksgiving...)
    - photo corners on a painting (top-left, and the same art turned 180 degrees at
      bottom-right): Home, Reflections, Exploring and About each have their own designs
    - a visitor beside the signature, painted dividers between sections of long pages
    - on scene days (Holy Week, Easter, Christmas, Epiphany) that day's scene takes the place
    - a  scene:  line in a reflection's or page's front matter pins one painting to that page
    Quick-exit pages get nothing."""
    d = d or today()
    pin = None
    m = _PIN_RE.search(content)
    if m:
        content = _PIN_RE.sub("", content)
        pin = find_scene(m.group(1))
        if not pin:
            print(f"note: scene '{m.group(1).strip()}' was not found (run python3 art.py --list)", file=sys.stderr)
    classes = (bodyclass or "").split()
    if "quick-exit" in classes:
        return content
    if pin is None and "on-guide" in classes:          # Your guide: the two cats at the open door, all year
        pin = find_scene("two-cats-at-the-screen-door")
    is_reflection = bool(is_reflection) and "home" not in classes
    key = page_key(content, d, is_home)
    role = page_role(classes, content, is_home, is_reflection)
    content = _signature(content, classes, d)
    content = _mid_dividers(content, classes, is_home, is_reflection, d)
    has_pic = '<img class="hero"' in content or '<img class="strip"' in content
    if pin and has_pic and 'class="hero scene' not in content and 'class="strip scene' not in content:
        return _as_scene(content, pin, _alt(pin))
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", content, re.S)
    front = is_home or is_reflection or bool(h1 and h1.group(1).strip() == "Reflections")   # the Reflections list counts too
    sc = scene_of_day(d, is_home, key) if front else None
    if sc and 'class="hero scene' not in content and 'class="strip scene' not in content:
        return _as_scene(content, sc[0], sc[1])
    if 'class="frame' in content:
        return content
    kind, pick = main_picture(d, key, story=front, is_home=is_home, steady=front)
    if role == "about":                      # the About pages keep one steady picture
        kind, pick = "painting", "hero.jpg"
    if kind == "scene":                       # a big scene takes the painting's place, no corners
        if has_pic:
            return _as_scene(content, pick, _alt(pick))
        if role == "exploring" and _EXP_RE.search(content):     # the Exploring page's picture can change too
            sw, sh = ART[pick]
            return _EXP_RE.sub(lambda m: (f'<img class="exp-scene" src="/decor-{pick}.webp" width="{sw}" height="{sh}" '
                                          f'alt="{_alt(pick)}" decoding="async">'), content, count=1)
        kind, pick = main_picture(d, key, paintings_only=True)
    content = _as_painting(content, pick)
    cs = corner_set(d)
    pool = corner_pool(cs, role)
    if not pool:
        return content
    name = pool[(key + (week_index(d) if is_home else 0)) % len(pool)]
    w, h = ART[name]
    tag = (f'<img class="corner {{pos}}" src="/decor-{name}.webp" width="{w}" '
           f'height="{h}" alt="" aria-hidden="true" loading="lazy" decoding="async">')
    def box(kind):
        def wrap(m):
            return (f'<span class="frame frame-{kind} k-{cs}">{m.group(0)}'
                    + tag.format(pos="tl") + tag.format(pos=("tr" if re.sub(r"-\d+$", "", name) in TOP_PAIR else "br")) + '</span>')
        return wrap
    content = _FRAME_RE.sub(lambda m: box(m.group(1))(m), content)
    content = _PHOTO_RE.sub(box("photo"), content)
    if role == "exploring":
        content = re.sub(r'<img src="/hero[^"]*\.jpg" alt="[^"]*">', box("exp"), content, count=1)
    return content


def social_choice(d, key=0, pin=None):
    """For make_social.py: (a picture that must be used or None, in-season pictures for the
    shuffle bag). A reflection's own  scene:  line or the day's scene (Good Friday, Easter,
    Christmas Eve, Epiphany...) is used as is; otherwise the bag gets what is in season."""
    must = find_scene(pin) if pin else None
    if not must:
        sc = scene_of_day(d, False, key)
        must = sc[0] if sc and sc[0] in ART else None
    tags = _art_tags(d)
    pool = [k for k in sorted(ART) if k.startswith("scene-")
            and _coll_of(k[len("scene-"):]) in tags and _coll_of(k[len("scene-"):]) not in NEVER_ROTATE]
    sp = story_pick(d, key, False)
    if sp and sp not in pool:
        pool.append(sp)
    return must, pool
'''

root = Path(".")
b = (root / "build.py").read_text(encoding="utf-8")
assert "seasons.frame(content, bodyclass, show_tag, new_here)" in b, "Run this from the wandering folder."
assert (root / "art.py").exists(), "Run patch_art_gallery.py first."
(root / "seasons.py").write_text(SEASONS, encoding="utf-8")
print("Done. Now: python3 build.py")
