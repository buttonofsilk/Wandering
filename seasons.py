"""Seasonal decorations for Button of Silk.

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
import os, re, zlib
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
}
EGGS = [k for k in ART if k.startswith("egg-")]
IVY = ["ivy-frosted-arc", "ivy-winterberry", "ivy-blue-spruce"]

# Seasonal purple accent (meteorological seasons). All pass contrast on cream.
ACCENTS = {"winter": "#5E5A8C", "spring": "#6B4FA3",
           "summer": "#7E46A6", "autumn": "#69445F"}
BASE_ACCENT = "#6B4FA3"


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


def scene_of_day(d):
    """The one-day paintings that replace the hero photo on the home page and on
    reflection pages: the nativity (Dec 24 to Jan 6), Good Friday, Easter morning.
    Returns (art name, alt text) or None. They go at the top of the page, where
    people on phones actually look, not above the footer."""
    e = easter(d.year)
    if d == e - timedelta(days=2):
        return ("scene-good-friday",
                "Three wooden crosses on a hill at sunset, the crown of thorns resting on a rock in front")
    if d == e:
        return ("scene-resurrection",
                "The empty tomb at sunrise, the stone rolled away and wildflowers in bloom")
    if (d.month == 12 and d.day >= 24) or (d.month == 1 and d.day <= 6):
        return ("nativity", "Mary and Joseph beside the newborn Jesus, wrapped in cloths and lying in a manger")
    return None


def corner_set(d):
    """Photo-corner art: Christmas holly from Advent to Epiphany, the tomb-stone
    buds on Good Friday and Holy Saturday, else the season."""
    e = easter(d.year)
    if e - timedelta(days=2) <= d < e:
        return "holy"
    return "christmas" if active_set(d) == "christmas" else vine_set(d)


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
body.prose .strip.scene{max-width:32rem;margin-left:auto;margin-right:auto}
.frame .corner{position:absolute;height:50%;width:auto;z-index:2;pointer-events:none;user-select:none}
.frame-strip .corner{height:58%}
.frame .corner.tl{top:-4%;left:-2%}
.frame .corner.br{bottom:-4%;right:-2%;transform:rotate(180deg)}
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


def frame(content, bodyclass="", is_home=False, is_reflection=False, d=None):
    """Dress the hero photo for the season: two corner pieces (top-left, and the
    same art turned 180 degrees at bottom-right). The photo itself is untouched.
    Not on quick-exit pages, nor on Good Friday and Holy Saturday."""
    d = d or today()
    if "quick-exit" in (bodyclass or ""):
        return content
    is_reflection = bool(is_reflection) and "home" not in (bodyclass or "").split()
    sc = scene_of_day(d) if (is_home or is_reflection) else None
    if sc and 'class="hero scene' not in content and 'class="strip scene' not in content:
        name, alt = sc
        sw, sh = ART[name]
        def _scene(m):
            return (f'<img class="{m.group(1)} scene" src="/decor-{name}.webp" width="{sw}" '
                    f'height="{sh}" alt="{alt}" style="aspect-ratio:{sw}/{sh};object-fit:contain;height:auto">')
        return _FRAME_RE.sub(_scene, content)
    cs = corner_set(d)
    if not cs or 'class="frame' in content:
        return content
    w, h = ART[f"corner-{cs}"]
    tag = (f'<img class="corner {{pos}}" src="/decor-corner-{cs}.webp" width="{w}" '
           f'height="{h}" alt="" aria-hidden="true" loading="lazy" decoding="async">')
    def wrap(m):
        return (f'<span class="frame frame-{m.group(1)}">{m.group(0)}'
                + tag.format(pos="tl") + tag.format(pos="br") + '</span>')
    return _FRAME_RE.sub(wrap, content)
