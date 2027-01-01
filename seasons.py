"""Seasonal decorations for Button of Silk.

One calendar, one place to edit. build.py calls decor(...) for every page and
gets back three strings: extra CSS, a band (under the header) and a foot piece
(above the footer). Nothing here ever runs on quick-exit pages.

Rules Hope set:
  - small, at the edges, never over reading text, no animation
  - Advent through Epiphany is Christmas; Lent and Good Friday stay quiet
  - Easter Sunday through Pentecost: little hidden eggs
  - the purple accent changes with the season

To add a season later: drop its art into static/ as decor-NAME.jpg, add the
sizes to ART below, and add a rule to active_set().
"""
import os, zlib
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
    """Frosted ivy: Advent through the end of February. Quiet in Lent."""
    if in_lent(d):
        return False
    return active_set(d) == "christmas" or season_of(d) == "winter"


def active_set(d):
    """Which decoration set is on today: 'christmas', 'easter' or None."""
    # Christmas: Advent Sunday through Epiphany (Jan 6)
    if (d.month == 1 and d.day <= 6) or d >= advent_start(d.year):
        return "christmas"
    e = easter(d.year)
    if in_lent(d):
        return None                              # Lent: quiet on purpose
    if e <= d <= e + timedelta(days=49):         # Easter Sunday .. Pentecost
        return "easter"
    return None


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
.decor-foot.sprig img{max-width:7rem}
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
@media (max-width:760px){
 .pvine-box{display:none}
 .decor-band{max-width:none;margin-left:-1.75rem;margin-right:-1.75rem;margin-bottom:.3rem}
 .decor-band img{max-height:none}
 .decor-foot{margin-top:1.6rem}
}
@media print{.decor{display:none !important}}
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
        if star and christmastide:
            foot = ('<div class="decor decor-foot" aria-hidden="true">'
                    + _img("nativity") + '</div>')
        elif christmastide and d >= xmas_day or (d.month == 1 and not is_home):
            foot = ('<div class="decor decor-foot divider" aria-hidden="true">'
                    + _img("poinsettia-divider") + '</div>')
        else:
            foot = ('<div class="decor decor-foot sprig" aria-hidden="true">'
                    + _img("holly-sprig") + '</div>')
    elif ivy_on(d) and not is_home:
        h = zlib.crc32((title or "").encode("utf-8"))
        foot = ('<div class="decor decor-foot ivy" aria-hidden="true">'
                + _img(IVY[h % len(IVY)]) + '</div>')
    elif which == "easter":
        h = zlib.crc32((title or "").encode("utf-8"))
        egg = EGGS[h % len(EGGS)]
        side = "left" if (h >> 8) % 2 == 0 else "right"
        foot = (f'<div class="decor decor-egg {side}" aria-hidden="true">'
                + _img(egg) + '</div>')
    return css, band, foot


def decorate_home(home, d=None):
    """Winter: Ducky's painted ivy vine replaces the drawn vine behind the three signs.

    The vine sits behind the signs; four leaves that cross a sign's edge are also
    painted in front (a leaves-only second image), so it weaves. Desktop only for now: phones stack the
    signs and the drawn vine is hidden there, so they get nothing until a vertical
    painted vine exists.
    """
    d = d or today()
    if not ivy_on(d) or home.count('<div class="signs">') != 1 or "has-pvine" in home:
        return home
    w, h = ART["vine-winter"]
    img = (f'<img class="pvine {{cls}}" src="/decor-vine-winter{{suffix}}.webp" width="{w}" '
           f'height="{h}" alt="" aria-hidden="true" decoding="async">')
    layers = ('<div class="pvine-box" aria-hidden="true">'
              + img.format(cls="back", suffix="") + img.format(cls="front", suffix="-front")
              + '</div>')
    return home.replace('<div class="signs">', '<div class="signs has-pvine">\n' + layers, 1)
