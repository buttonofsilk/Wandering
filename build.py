#!/usr/bin/env python3
"""Wandering Through God's Word with Wonder - site generator."""

import os, re, sys, html, shutil
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from email.utils import format_datetime
from pathlib import Path
import seasons

# ---- Settings -------------------------------------------------------------
SITE_TITLE  = "Wandering Through God's Word with Wonder"
SITE_DESC   = "Daily Scripture reflections that invite you to slow down, linger, and wander through God's Word."
SITE_URL    = "https://buttonofsilk.org"
AUDIO_BASE  = "https://pub-6c9bf33f564e4cc0ac3329b9f8469991.r2.dev"
AUTHOR      = "Hope A Little"
# Public byline on Apple and Spotify. The owner field below stays personal,
# because that is the contact Apple uses to verify the feed.
SHOW_AUTHOR = "Button of Silk"
EMAIL       = "hope@buttonofsilk.org"
COVER       = SITE_URL + "/cover.jpg"
TIMEZONE    = "America/Denver"
# Shown on any reflection with "support: true" in its front matter.
SUPPORT_URL  = "/safety-and-help/"
SUPPORT_TEXT = ("This reflection touches on abuse and misused authority. "
                "If that is close to home, there is ")
SUPPORT_LINK = "help and a list of resources"

import json as _json
import urllib.parse
_vf = Path(__file__).parent / "verses.json"
VERSES = _json.loads(_vf.read_text(encoding="utf-8")) if _vf.exists() else {}
_REF = re.compile(r"\b((?:[123]\s+)?[A-Z][a-z]+)\s+(\d+)(?::\d+)?(?:\s*-\s*\d+(?::\d+)?)?(?:\s*,\s*\d+(?:\s*-\s*\d+)?(?!\s*[A-Z]))*")


def link_refs(text):
    """Turn every Scripture reference into a link to the passage in NASB 1995."""
    def one(m):
        ref = m.group(0)
        q = urllib.parse.quote_plus(ref)
        return (f'<a href="https://www.biblegateway.com/passage/?search={q}'
                f'&version=NASB1995" target="_blank" rel="noopener">{ref}</a>')
    return _REF.sub(one, text)


def expand_refs(text):
    """Wrap any cached Scripture reference so its text can be opened."""
    def one(m):
        ref = m.group(0)
        verse = VERSES.get(ref)
        if not verse:
            return ref
        chap = f"{m.group(1)} {m.group(2)}".replace(" ", "+")
        link = ("https://www.biblegateway.com/passage/?search="
                f"{chap}&version=NASB1995")
        return (f'<span class="ref"><button type="button" class="ref-open">'
                f'{html.escape(ref)}</button>'
                f'<span class="ref-text">{html.escape(verse)}'
                f'<a href="{link}" target="_blank" rel="noopener">'
                f'Read the whole chapter</a></span></span>')
    return _REF.sub(one, text)

SUBSCRIBE = """<p class="inbox-bridge">Prefer it in your inbox?</p>
<form class="subscribe" action="https://buttondown.com/api/emails/embed-subscribe/Hopelittle414" method="post">
<label class="sr-only" for="bd-email">Email address</label>
<input type="email" id="bd-email" name="email" placeholder="you@example.com" required>
<input type="hidden" value="1" name="embed">
<button type="submit">Subscribe</button>
<p class="note">Just the Reflections, please</p>
</form>"""

ROOT   = Path(__file__).parent
SRC    = ROOT / "reflections"
PAGES  = ROOT / "pages"
OUT    = ROOT / "public"
STATIC = ROOT / "static"

def slugify(s):
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")

def _scene_marker(meta):
    """A  scene: slug  line in front matter asks seasons.frame() to pin that painting."""
    s = re.sub(r"[^A-Za-z0-9_-]", "", str(meta.get("scene", "")))
    return f"<!--scene:{s}-->" if s else ""

# ---- Front matter (reflections) -------------------------------------------
def parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"Missing front matter in {path.name}")
    meta, body = {}, m.group(2).strip()
    lines = m.group(1).split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or ":" not in line:
            i += 1
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v == "|":
            block = []
            i += 1
            while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                block.append(lines[i][2:] if lines[i].startswith("  ") else "")
                i += 1
            meta[k] = "\n".join(block).strip("\n")
            continue
        if v.startswith("[") and v.endswith("]"):
            v = [t.strip() for t in v[1:-1].split(",") if t.strip()]
        meta[k] = v
        i += 1
    meta["slug"] = path.stem
    meta["body"] = body
    for req in ("date", "title", "scripture"):
        if req not in meta:
            raise ValueError(f"{path.name} is missing '{req}'")
    return meta

# ---- Front matter + simple markdown (standalone pages) --------------------
def parse_simple_page(path):
    """Parses a pages/*.md file: front matter + simple markdown.
    Blank line = new paragraph. '## ' = heading. '> ' = pull-quote."""
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    if not m:
        raise ValueError(f"Missing front matter in {path.name}")
    meta = {}
    for line in m.group(1).split("\n"):
        if not line.strip() or ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    body_raw = m.group(2).strip()

    def render_text(s):
        links = []
        def stash(m):
            links.append((m.group(1), m.group(2)))
            return f"\x00LINK{len(links)-1}\x00"
        stashed = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", stash, s)
        escaped = html.escape(stashed)
        for i, (t, u) in enumerate(links):
            anchor = f'<a href="{html.escape(u)}" target="_blank" rel="noopener">{html.escape(t)}</a>'
            escaped = escaped.replace(f"\x00LINK{i}\x00", anchor)
        return escaped

    html_parts = []
    _open = []
    sections = []
    SPRIG_SVG = ('<svg class="pair-sprig" viewBox="0 0 20 12" aria-hidden="true">'
     '<path d="M1 6 H13" stroke="currentColor" stroke-width="1.1" fill="none" stroke-linecap="round"/>'
     '<ellipse cx="7" cy="3.4" rx="3.4" ry="1.8" transform="rotate(-24 7 3.4)" fill="currentColor" opacity=".85"/>'
     '<ellipse cx="7" cy="8.6" rx="3.4" ry="1.8" transform="rotate(24 7 8.6)" fill="currentColor" opacity=".85"/></svg>')
    FLOURISH_L = '<svg class="sprig flip" viewBox="0 0 40 20" aria-hidden="true"><path d="M2 10 H34" stroke="currentColor" stroke-width="1.2" fill="none" stroke-linecap="round"/><ellipse cx="16" cy="6" rx="7" ry="3.4" transform="rotate(-22 16 6)" fill="currentColor" opacity=".85"/><ellipse cx="16" cy="14" rx="7" ry="3.4" transform="rotate(22 16 14)" fill="currentColor" opacity=".85"/></svg>'
    FLOURISH_R = '<svg class="sprig" viewBox="0 0 40 20" aria-hidden="true"><path d="M2 10 H34" stroke="currentColor" stroke-width="1.2" fill="none" stroke-linecap="round"/><ellipse cx="16" cy="6" rx="7" ry="3.4" transform="rotate(-22 16 6)" fill="currentColor" opacity=".85"/><ellipse cx="16" cy="14" rx="7" ry="3.4" transform="rotate(22 16 14)" fill="currentColor" opacity=".85"/></svg>'
    in_cards = False
    card_open = False
    in_pairs = False
    for block in body_raw.split("\n\n"):
        block = block.strip()
        if not block:
            continue
        if block.startswith("@cards"):
            cls = "cards two" if block.startswith("@cards2") else "cards"
            html_parts.append(f'<div class="{cls}">')
            in_cards, card_open = True, False
        elif block.startswith("@pairs"):
            html_parts.append('<div class="pairs">')
            in_pairs = True
        elif block.startswith("@end") and (in_cards or in_pairs):
            if card_open:
                html_parts.append("</div>")
            html_parts.append("</div>")
            in_cards = card_open = in_pairs = False
        elif in_pairs and "|" in block:
            a, b = [x.strip() for x in block.split("|", 1)]
            html_parts.append(
                f'<div class="pair"><span>{expand_refs(render_text(a))}</span>'
                f'<span class="pair-and">and</span>'
                f'<span>{expand_refs(render_text(b))}</span></div>')
        elif block.startswith("### "):
            if in_cards:
                if card_open:
                    html_parts.append("</div>")
                html_parts.append('<div class="card">')
                card_open = True
            html_parts.append(f"<h3>{render_text(block[4:].strip())}</h3>")
        elif block.startswith("# "):
            html_parts.append(f"<h1>{render_text(block[2:].strip())}</h1>")
        elif block.startswith("## "):
            _title = block[3:].strip()
            _anchor = slugify(_title)
            sections.append((_title, _anchor))
            html_parts.append(f'<h2 id="{_anchor}">{render_text(_title)}</h2>')
        elif block.startswith(">> "):
            _v = block[3:].strip()
            if "|" in _v:
                _v, _cite = _v.rsplit("|", 1)
                _cite = f'<cite>{render_text(_cite.strip())}</cite>'
            else:
                _cite = ""
            html_parts.append(
                f'<blockquote class="verse">{render_text(_v.strip())}{_cite}</blockquote>')
        elif block.startswith("> "):
            html_parts.append(f"<blockquote>{render_text(block[2:].strip())}</blockquote>")
        elif block.startswith("~") and block.endswith("~") and len(block) > 1:
            html_parts.append(f'<p class="signature">{render_text(block[1:-1].strip())}</p>')
        elif block.startswith("@jump["):
            _jl = [x.strip() for x in block.split("\n") if x.strip()]
            _jm = re.match(r"@jump\[([^\]]*)\]", _jl[0])
            _lead = _jm.group(1) if _jm else "Skip to what you need"
            _items = []
            for _x in _jl[1:]:
                if "|" in _x:
                    _lt, _lh = _x.rsplit("|", 1)
                    _items.append(f'<li><a href="{html.escape(_lh.strip())}">{render_text(_lt.strip())}</a></li>')
            html_parts.append(
                f'<nav class="jump" aria-label="{html.escape(_lead)}">'
                f'<p class="jump-lead">{render_text(_lead)}</p>'
                f'<ul>{"".join(_items)}</ul></nav>')
        elif block.startswith("@safety"):
            html_parts.append('<div class="safety">'); _open.append("</div>")
        elif block.startswith("@wide"):
            html_parts.append('<div class="band-wide">'); _open.append("</div>")
        elif block.startswith("@full"):
            html_parts.append('<div class="band-full">'); _open.append("</div>")
        elif block.startswith("@end"):
            html_parts.append(_open.pop() if _open else "")
        elif block.startswith("@details["):
            _m = re.match(r"@details\[([^\]]*)\]", block)
            _sum = _m.group(1) if _m else "Read more"
            html_parts.append(f'<details><summary>{render_text(_sum)}</summary>')
            _open.append("</details>")
        elif block.startswith("@flourish["):
            _m = re.match(r"@flourish\[([^\]]*)\]", block)
            _txt = _m.group(1) if _m else ""
            html_parts.append(f'<p class="flourish">{render_text(_txt)}</p>')
        elif block.startswith("@graphic["):
            _m = re.match(r"@graphic\[([^\]]*)\]\(([^)]+)\)(?:\(([^)]+)\))?", block)
            if _m:
                _alt, _src, _full = _m.groups()
                _full = _full or _src
                html_parts.append(
                    f'<figure class="graphic inset">'
                    f'<a href="{html.escape(_full)}" target="_blank" rel="noopener">'
                    f'<img src="{html.escape(_src)}" alt="{html.escape(_alt)}" loading="lazy">'
                    f'</a><figcaption>Open the full size image</figcaption></figure>')
            else:
                html_parts.append(f"<p>{render_text(block)}</p>")
        elif block.startswith("@beside[") or block.startswith("@banner["):
            _kind = "beside" if block.startswith("@beside[") else "banner"
            _m = re.match(r"@\w+\[([^\]]*)\]\(([^)]+)\)", block)
            if _m:
                _alt, _src = _m.groups()
                html_parts.append(
                    f'<img class="content-photo {_kind}" src="{html.escape(_src)}" '
                    f'alt="{html.escape(_alt)}">')
            else:
                html_parts.append(f"<p>{render_text(block)}</p>")
        elif block.startswith("@button["):
            _m = re.match(r"@button\[([^\]]*)\]\(([^)]+)\)", block)
            if _m:
                _lab, _href = _m.groups()
                html_parts.append(
                    f'<p class="btn-row"><a class="btn" href="{html.escape(_href)}">'
                    f'{render_text(_lab)}</a></p>')
            else:
                html_parts.append(f"<p>{render_text(block)}</p>")
        elif block.startswith("@invite["):
            _m = re.match(r"@invite\[([^\]]*)\]", block)
            html_parts.append(
                f'<p class="invite">{render_text(_m.group(1) if _m else "")}'
                f'<a href="mailto:{EMAIL}">{EMAIL}</a></p>')
        elif block.startswith("@refs["):
            _m = re.match(r"@refs\[([^\]]*)\]", block)
            html_parts.append(
                f'<p class="refs">{expand_refs(render_text(_m.group(1) if _m else ""))}</p>')
        elif block.startswith("@audio["):
            _m = re.match(r"@audio\[([^\]]*)\]\(([^)]+)\)", block)
            if _m:
                _label, _file = _m.groups()
                _url = _file if _file.startswith(("/", "http")) else f"{AUDIO_BASE}/{_file}"
                _lab = f'<p class="audio-label">{render_text(_label)}</p>' if _label else ""
                html_parts.append(
                    f'<div class="page-audio">{_lab}'
                    f'<audio controls preload="metadata" src="{html.escape(_url)}"></audio></div>')
            else:
                html_parts.append(f"<p>{render_text(block)}</p>")
        elif block.startswith("!["):
            _m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", block)
            if _m:
                _alt, _src = _m.groups()
                html_parts.append(f'<img class="content-photo" src="{html.escape(_src)}" alt="{html.escape(_alt)}">')
            else:
                html_parts.append(f"<p>{render_text(block)}</p>")
        elif block.startswith("- "):
            items = "".join(f"<li>{link_refs(render_text(line[2:].strip()))}</li>"
                            for line in block.split("\n")
                            if line.strip().startswith("- "))
            html_parts.append(f"<ul>{items}</ul>")
        elif False:
            items = "".join(f"<li>{render_text(line[2:].strip())}</li>"
                            for line in block.split("\n") if line.strip().startswith("- "))
            html_parts.append(f"<ul>{items}</ul>")
        elif in_cards and "\n" in block:
            _lines = "<br>".join(expand_refs(render_text(x.strip()))
                                 for x in block.split("\n") if x.strip())
            html_parts.append(f"<p>{_lines}</p>")
        else:
            html_parts.append(f"<p>{render_text(block)}</p>")
    while _open:
        html_parts.append(_open.pop())
    meta["body_html"] = "\n".join(html_parts)
    meta["sections"] = sections
    meta.setdefault("slug", path.stem)
    return meta

# ---- Page shell -----------------------------------------------------------
NAV = """<div class="trail-wrap">
<button class="trail-toggle" aria-label="Open trail guide">
  <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M3.5 7h17M3.5 12h17M3.5 17h17"/></svg>
  Trail Guide
</button>
<div id="trail-panel" class="trail-panel">
  <a class="tp-saved" href="/reconciled-to-god/">What does it mean to be reconciled to God?</a>
  <a href="/reflections/">Reflections</a>
  <a href="/exploring/">Exploring</a>
  <a href="/ways-to-wander/">Ways to Wander</a>
  <a href="/about/">About</a>
</div>
</div>"""

def page(title, content, desc=None, bodyclass="", nav=NAV, show_tag=False, back_link=None, new_here=False, noindex=False, after_footer=""):
    _dcss, _dband, _dfoot = seasons.decor(title, show_tag, bodyclass, new_here)
    content = seasons.frame(content, bodyclass, show_tag, new_here)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc or SITE_DESC)}">{'<meta name="robots" content="noindex, nofollow">' if noindex else ''}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Great+Vibes&family=Dancing+Script:wght@500;600&family=Kalam:wght@400;700&family=Lato:ital,wght@0,400;1,400&display=swap" rel="stylesheet">
<link rel="alternate" type="application/rss+xml" title="{html.escape(SITE_TITLE)}" href="/feed.xml">
<script src="/trail.js" defer></script>
<style>
:root {{
  --green:#1A2D1D; --sage:#3D6B80; --cream:#FCFCFB;
  --tan:#E8E6DF; --ink:#1A2D1D; --muted:#1A2D1D;
  --paper:#F7F3E8; --lupine:#6B4FA3; --lavender:#B9A6DC;
}}
*{{box-sizing:border-box}}
body{{margin:0;overflow-x:hidden;background:var(--cream);color:var(--ink);
 font:1.05rem/1.7 Georgia,"Times New Roman",serif}}
.wrap{{max-width:40rem;margin:0 auto;padding:2rem 1.75rem 4rem;
 background:rgba(251,249,244,.94);border-radius:2px}}
body.home .wrap{{max-width:min(86vw,60rem)}}
body.prose .wrap{{max-width:min(94vw,58rem);padding-left:5rem;padding-right:5rem}}
@media (max-width:720px){{
  body.prose .wrap{{padding-left:1.25rem;padding-right:1.25rem}}
}}
body::before{{content:"";position:fixed;inset:0;z-index:-1;
 background:url("/hero.jpg") no-repeat center center;background-size:cover;
 filter:grayscale(.25) sepia(.12);
 opacity:.16;pointer-events:none}}
body.wide .wrap{{max-width:min(86vw,80rem)}}
a{{color:var(--green)}}
::selection{{background:var(--lavender);color:var(--green)}}
a:focus-visible,button:focus-visible,summary:focus-visible{{outline:2px solid var(--lupine);outline-offset:3px}}
header.site{{text-align:center;padding:0.5rem 0 0.5rem}}
header.site img{{max-width:44rem;width:100%;height:auto}}
header.site .tag{{color:var(--sage);font-style:italic;font-weight:600;margin-top:.5rem}}
h1{{color:var(--green);font-weight:600;font-size:1.9rem;line-height:1.3;margin:0 0 .3rem}}
h2{{color:var(--green);font-weight:600;font-size:1.35rem;margin:2.5rem 0 .5rem}}
.meta{{color:var(--muted);font-size:1.12rem;margin-bottom:1.5rem}}
.scripture{{color:var(--sage);font-style:italic}}
.band-wide{{width:min(94vw,72rem);max-width:none;margin-left:50%;
 transform:translateX(-50%);margin-top:2.5rem;margin-bottom:2.5rem}}
.band-full{{width:100vw;max-width:none;margin-left:50%;
 transform:translateX(-50%);margin-top:2.5rem;margin-bottom:2.5rem}}
.page-audio{{margin:1.2rem 0 2rem}}
.graphic{{margin:2.2rem 0;padding:0}}
.graphic.inset{{max-width:30rem;margin-left:auto;margin-right:auto}}
.graphic img{{width:100%;height:auto;display:block;border:1px solid var(--tan)}}
.graphic figcaption{{text-align:center;font-style:italic;color:var(--sage);
 font-size:.88rem;margin-top:.5rem}}
.page-audio audio{{width:100%;max-width:32rem;display:block}}
.audio-label{{font-style:italic;color:var(--sage);font-size:.95rem;margin:0 0 .5rem}}
details{{margin:1rem 0 2rem}}
details summary{{cursor:pointer;font-style:italic;color:var(--sage);
 font-size:.95rem;list-style:none}}
details summary::-webkit-details-marker{{display:none}}
details summary::before{{content:"";display:inline-block;width:0;height:0;
 border-left:.4rem solid var(--sage);border-top:.28rem solid transparent;
 border-bottom:.28rem solid transparent;opacity:.55;flex-shrink:0;
 margin-right:.5rem;transform-origin:.15rem 50%;transition:transform .15s}}
details[open] > summary::before{{transform:rotate(90deg)}}
.scripture a,.alongside a{{color:inherit;text-decoration:none;
 border-bottom:1px dotted var(--sage)}}
.scripture a:hover,.alongside a:hover{{color:var(--lupine)}}
.further{{margin:2rem 0 0;font-style:italic;color:var(--sage);font-size:.95rem}}
.further a{{color:inherit;text-decoration:none;border-bottom:1px dotted var(--sage)}}
.further a:hover{{color:var(--lupine)}}
.alongside{{color:var(--muted);font-style:italic;font-size:.85rem;
 opacity:.8;margin:-1.1rem 0 1.5rem}}
audio{{width:100%;margin:1.5rem 0}}
audio::-webkit-media-controls-enclosure{{background:var(--paper);
 border:1px solid var(--tan);border-radius:2rem}}
audio::-webkit-media-controls-panel{{background:var(--paper)}}
audio::-webkit-media-controls-current-time-display,
audio::-webkit-media-controls-time-remaining-display{{color:var(--green);
 font-family:Georgia,serif;text-shadow:none}}
.body-image{{width:100%;height:auto;display:block;margin:1.8rem 0;
 border:1px solid var(--tan)}}
.compare{{margin:2.2rem 0;border:1px solid var(--tan);border-radius:2px;
 overflow:hidden}}
.compare-row{{display:grid;grid-template-columns:1fr 1.4fr 1.4fr}}
.compare-row:not(:last-child){{border-bottom:1px solid var(--tan)}}
.compare-head{{background:var(--green);color:var(--cream);
 font-style:italic;font-size:.95rem}}
.compare-head .compare-cell{{padding:.7rem .9rem}}
.compare-cell{{padding:.85rem .9rem;font-size:.95rem;line-height:1.65;
 border-right:1px solid var(--tan)}}
.compare-cell:last-child{{border-right:none}}
.compare-row:not(.compare-head) .compare-cell:first-child{{
 background:var(--paper);font-style:italic;color:var(--sage);font-weight:600}}
.compare-label{{display:none}}
@media (max-width:700px){{
  .compare-head{{display:none}}
  .compare-row{{display:block;padding:.9rem 1rem;
   border-bottom:2px solid var(--tan)}}
  .compare-cell{{padding:.3rem 0;border-right:none;display:block}}
  .compare-row:not(.compare-head) .compare-cell:first-child{{
   background:none;font-size:1.02rem;margin-bottom:.3rem}}
  .compare-label{{display:block;font-style:italic;color:var(--sage);
   font-size:.82rem;margin-top:.6rem}}
}}
.themes{{margin-top:2rem}}
.walk{{display:grid;grid-template-columns:1fr auto 1fr;gap:1.5rem;align-items:start;
 margin:2.5rem 0 0;padding-top:1.5rem;border-top:1px solid var(--tan)}}
.walk a{{display:flex;flex-direction:column;gap:.2rem;text-decoration:none}}
.walk a.next{{align-items:flex-end;text-align:right;grid-column:3}}
.walk .here{{font-style:italic;color:var(--muted);opacity:.6;font-size:.95rem;
 text-align:center;white-space:nowrap;padding-top:1.1rem}}
.walk .dir{{font-size:.85rem;font-style:italic;color:var(--sage);opacity:.8}}
.walk .ttl{{font-size:1.05rem;font-style:italic;color:var(--green);line-height:1.4}}
.walk a:hover .ttl{{color:var(--lupine)}}
@media (max-width:560px){{
  .walk{{grid-template-columns:1fr;gap:1rem;text-align:center}}
  .walk a,.walk a.next{{align-items:center;text-align:center;grid-column:1}}
  .walk .here{{padding-top:0;order:-1}}
}}
.themes span{{display:inline-block;background:var(--tan);color:var(--green);
 font-size:.8rem;padding:.2rem .7rem;border-radius:1rem;margin:0 .3rem .3rem 0}}
ul.list{{list-style:none;padding:0}}
ul.list li{{padding:1rem 0;border-bottom:1px solid var(--tan)}}
ul.list a{{text-decoration:none;font-size:1.15rem}}
ul.list a:hover{{color:var(--lupine);text-decoration:underline}}
ul.list .sub{{color:var(--muted);font-size:.88rem;margin-top:.2rem}}
.welcome p{{margin:1.5rem 0}}
.today h3{{margin:0 0 .3rem;font-size:1.4rem}}
.today h3 a{{text-decoration:none;color:var(--green)}}
.today h3 a:hover{{color:var(--lupine);text-decoration:underline}}
.hero{{width:100%;max-width:none;aspect-ratio:2/1;height:auto;object-fit:cover;object-position:center 78%;display:block;margin-top:1.5rem}}
.home-split{{display:grid;grid-template-columns:1fr 1fr;gap:2.5rem;
 align-items:center;margin-top:4.5rem}}
.home-split .hero{{margin-top:0}}
.home-split .welcome{{padding-left:1.5rem}}
.home-split .welcome p{{margin:0;font-size:1.15rem;line-height:1.9;max-width:34rem;
 text-indent:1.4rem}}
@media (max-width:760px){{
  .home-split{{grid-template-columns:1fr;gap:1.5rem}}
}}
.strip{{width:100%;aspect-ratio:7/2;height:auto;object-fit:cover;object-position:center 30%;display:block;margin:1.5rem 0 1.5rem}}
body.prose .strip{{width:100%;max-width:100%;margin-left:0;transform:none}}
.sprig{{width:2.2rem;height:1.1rem;vertical-align:middle;color:var(--sage);display:inline-block}}
.sprig.flip{{transform:scaleX(-1)}}
.enter{{text-align:center;margin:0.4rem 0 0.8rem}}
.enter a{{display:inline-block;text-decoration:none;font-size:1.5rem;color:var(--green)}}
.enter a:hover{{color:var(--lupine)}}
.enter a:hover .sprig{{color:var(--lupine)}}
.enter-row{{text-align:center;margin:0.6rem 0 0}}
.menu-corner{{display:flex;justify-content:flex-end;margin:0 0 .3rem}}
@media (max-width:600px){{
  .menu-corner{{justify-content:center;margin-bottom:.8rem}}
}}
.enter-row + p.enter{{margin-top:0.2rem}}
.signs{{position:relative;display:flex;justify-content:center;align-items:stretch;
 gap:1.1rem;flex-wrap:wrap;margin:1.2rem auto 1.6rem;
 max-width:50.2rem}}
.sign{{position:relative;z-index:1;display:flex;flex-direction:column;justify-content:center;
 min-width:0;max-width:16rem;flex:1 1 11rem;
 padding:.6rem 1.9rem .65rem 1.3rem;
 background:var(--paper);border-left:3px solid var(--sage);
 clip-path:polygon(0 0,calc(100% - 1.1rem) 0,100% 50%,calc(100% - 1.1rem) 100%,0 100%);
 filter:drop-shadow(1px 0 0 var(--sage)) drop-shadow(-1px 0 0 var(--sage))
 drop-shadow(0 1px 0 var(--sage)) drop-shadow(0 -1px 0 var(--sage))
 drop-shadow(0 4px 5px rgba(26,45,29,.24));
 text-decoration:none;text-align:left}}
.exp{{display:grid;grid-template-columns:minmax(0,42%) minmax(0,1fr);
 gap:3rem;align-items:center;margin-top:1.5rem}}
.exp > img{{width:100%;height:auto;display:block;border:1px solid var(--tan)}}
.exp h1{{font-weight:600;font-size:2.1rem;margin:0 0 .3rem;text-align:left}}
.exploring-lead{{font-style:italic;color:var(--sage);margin:0 0 1rem}}
.trail{{position:relative;height:31rem;margin:1.2rem 0 0}}
.trail svg{{position:absolute;inset:0;width:100%;height:100%;overflow:visible}}
.stop{{position:absolute;left:0;right:0;transform:translateY(-50%);
 text-decoration:none;display:block}}
.stop .dot{{position:absolute;top:50%;margin-top:-.53rem;margin-left:-.53rem;
 width:1.05rem;height:1.05rem;border-radius:50%;background:var(--paper);
 border:3px solid var(--sage);box-shadow:0 1px 3px rgba(26,45,29,.22)}}
.stop .tx{{position:absolute;top:50%;transform:translateY(-50%);
 display:block;max-width:19rem}}
.stop .nm{{display:block;font-family:"Kalam",Georgia,serif;font-size:1.34rem;
 color:var(--green);line-height:1.15}}
.stop .ds{{display:block;font-family:"Lato",Georgia,serif;font-style:italic;
 font-size:.88rem;color:var(--sage);line-height:1.35}}
.stop:hover .dot{{background:var(--lupine)}}
.stop:hover .nm{{color:var(--lupine)}}
@media (max-width:760px){{
  .exp{{grid-template-columns:1fr;gap:1.5rem}}
  .trail{{height:auto;padding-left:1.7rem}}
  .trail svg{{display:none}}
  .stop{{position:static;transform:none;padding:.9rem 0;
   border-bottom:1px solid rgba(232,230,223,.8)}}
  .stop:last-child{{border-bottom:none}}
  .stop .dot{{position:absolute;left:0 !important;margin-left:0;top:1.5rem}}
  .stop .tx{{position:static;transform:none;max-width:none}}
}}
.vine,.vine-front{{position:absolute;left:-3%;right:-3%;top:50%;
 transform:translateY(-50%);width:106%;height:12rem;pointer-events:none;
 overflow:visible;color:rgba(61,107,128,.46)}}
.vine{{z-index:0}}
.vine-front{{z-index:2}}
@media (max-width:760px){{.vine,.vine-front{{display:none}}}}
.sign .lab{{font-size:1.14rem;color:var(--green);line-height:1.25}}
.sign .sub{{font-size:.85rem;font-style:italic;color:var(--sage);
 margin-top:.1rem;line-height:1.35}}
.sign:hover{{background:#F2EDDE}}
.sign:hover .lab{{color:var(--lupine)}}
@media (max-width:760px){{
  .signs{{flex-direction:column;align-items:stretch;gap:.7rem}}
  .sign{{max-width:none;flex:0 0 auto}}
}}
.back{{text-align:center;margin:.2rem 0 0}}
.back a{{display:inline-block;padding:.4rem .6rem;font-size:1.1rem;
 font-style:italic;color:var(--sage);text-decoration:none}}
.back a:hover{{color:var(--lupine)}}
.back .sep{{color:var(--tan);margin:0 .3rem}}
.podcast-links{{display:flex;gap:2.2rem;flex-wrap:wrap;justify-content:center;margin:1.5rem 0 0}}
.podcast-links a{{color:var(--green);text-decoration:none;font-style:italic;font-size:1.1rem}}
.podcast-links a:hover{{color:var(--lupine)}}
.leaf{{width:1.4rem;height:.85rem;vertical-align:middle;color:var(--sage);
 display:inline-block;margin-left:.35rem;opacity:.7}}
.podcast-links a:hover .leaf{{color:var(--lupine);opacity:1}}
.sr-only{{position:absolute;width:1px;height:1px;padding:0;margin:-1px;
 overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}}
.inbox-bridge{{text-align:center;font-style:italic;color:var(--green);margin:1.1rem 0 0}}
.invite{{text-align:center;font-style:italic;color:var(--sage);
 margin:1.8rem auto 0;max-width:32rem;line-height:1.7;font-size:1.02rem}}
.invite a{{display:table;margin:.15rem auto 0;color:var(--green);
 font-style:normal;text-decoration:none;border-bottom:1px dotted var(--sage)}}
.invite a:hover{{color:var(--lupine)}}
body.ways h1{{text-align:center;font-size:2.3rem;margin-top:1.5rem}}
body.ways .lead{{text-align:center;margin:.6rem auto 0;max-width:32rem}}
body.ways .podcast-links{{margin:.7rem 0 0}}
.subscribe{{margin:.8rem 0 1rem;text-align:center}}
.subscribe input[type=email]{{padding:.55rem .8rem;border:1px solid var(--tan);background:var(--paper);
 color:var(--ink);font-family:Georgia,serif;font-size:1rem;width:100%;max-width:20rem}}
.subscribe button{{display:block;margin:.7rem auto 0;padding:.5rem 1.3rem;background:transparent;
 color:var(--sage);border:1px solid var(--tan);font-family:Georgia,serif;font-style:italic;
 font-size:.95rem;cursor:pointer}}
.subscribe button:hover{{color:var(--green);border-color:var(--lupine)}}
.subscribe .note{{color:var(--muted);font-size:.82rem;opacity:.7;margin-top:.9rem}}
.home-saved{{text-align:center;margin:2.6rem auto 0;max-width:36rem}}
.home-saved a{{font-style:italic;font-size:1.2rem;color:var(--green);
 text-decoration:none;border-bottom:1px dotted var(--sage);
 padding-bottom:.2rem;line-height:1.7}}
.home-saved a:hover{{color:var(--lupine)}}
.saved-here{{text-align:center;margin:2.8rem 0 0}}
.saved-here a{{font-style:italic;font-size:1.15rem;color:var(--green);
 text-decoration:none;border-bottom:1px dotted var(--sage);padding-bottom:.2rem}}
.saved-here a:hover{{color:var(--lupine)}}
.home-verse{{text-align:center;font-style:italic;color:var(--green);font-size:1.15rem;
 max-width:36rem;margin:1.2rem auto 0;line-height:1.7}}
.new-here{{text-align:center;margin:1.4rem 0 1.2rem}}
.new-here a{{display:inline-block;padding:.6rem 1.3rem;border:1px solid var(--tan);
 border-radius:2rem;background:transparent;font-size:1.05rem;font-style:italic;
 color:var(--green);text-decoration:none}}
.new-here a:hover{{border-color:var(--lupine);color:var(--lupine)}}
.new-here a:hover{{color:var(--lupine);opacity:1}}
.content-photo{{max-width:22rem;width:100%;height:auto;display:block;margin:1.5rem auto;
 border:1px solid var(--tan)}}
#but-why-button-of-silk{{font-family:"Great Vibes",cursive;font-size:2.4rem;font-weight:normal;color:var(--green);text-align:center}}
.signature{{font-family:"Great Vibes",cursive;font-size:4rem;color:var(--green);text-align:right;margin-top:1.5rem}}
.about-intro{{display:flex;gap:2.5rem;align-items:center;margin:2rem 0}}
.about-photo{{width:9rem;height:11rem;object-fit:cover;border-radius:6px;
 border:1px solid var(--tan);flex-shrink:0}}
.about-intro-text p{{margin:0 0 .8rem}}
.about-footer{{margin-top:2.5rem;padding-top:1.2rem;border-top:1px solid var(--tan)}}
.orientation{{margin-bottom:1rem}}
.archive{{margin-top:1rem}}
.archive details{{border:none;margin:0}}
.archive .book > summary{{font-size:1.25rem;color:var(--green);
 padding:.7rem 0;border-bottom:1px solid var(--tan);cursor:pointer;
 list-style:none;display:flex;align-items:center}}
.archive .chap > summary{{font-size:1.05rem;font-style:italic;color:var(--sage);
 padding:.5rem 0 .5rem 1.4rem;cursor:pointer;list-style:none;
 display:flex;align-items:center}}
.archive summary::-webkit-details-marker{{display:none}}
.archive .count{{margin-left:auto;font-size:.85rem;font-style:normal;
 color:var(--muted);opacity:.5}}
.archive .chap .list{{padding-left:2.6rem;margin:.2rem 0 .8rem}}
body.list-cols .wrap ul{{columns:14rem 3;column-gap:2.5rem;
 margin:.6rem 0 1.6rem;padding-left:1.2rem}}
body.list-cols .wrap ul li{{break-inside:avoid;padding:.12rem 0;
 font-style:italic;color:var(--sage)}}
body.list-cols .wrap h2{{margin-top:2rem}}
.cards{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
 gap:2.8rem 2.4rem;margin:2.2rem 0 1rem}}
.cards.two{{grid-template-columns:repeat(2,minmax(0,1fr));gap:3rem}}
.card{{border-top:1px solid var(--tan);padding-top:.9rem}}
.card h3{{font-size:1.18rem;font-weight:normal;margin:0;line-height:1.35}}
.card p{{font-style:italic;color:var(--sage);font-size:.98rem;
 margin:.7rem 0 0;line-height:1.85}}
.card p:last-child{{font-style:normal;color:var(--muted);font-size:.92rem;
 opacity:.8;margin-top:.9rem;line-height:1.6}}
.ref{{position:relative;display:inline-block}}
.ref-open{{background:none;border:none;padding:0;font:inherit;color:inherit;
 cursor:pointer;border-bottom:1px dotted var(--sage);text-align:left}}
.ref-open:hover{{color:var(--lupine)}}
.ref-text{{display:none;position:absolute;left:0;top:100%;z-index:40;
 width:min(24rem,80vw);margin-top:.4rem;padding:1rem 1.1rem;
 background:var(--paper);border:1px solid var(--tan);
 box-shadow:0 8px 24px rgba(0,0,0,.12);border-radius:2px;
 font-style:normal;color:var(--ink);font-size:.95rem;line-height:1.7;
 text-align:left;white-space:normal}}
.ref.open .ref-text{{display:block}}
.ref-text a{{display:block;margin-top:.8rem;font-size:.85rem;
 font-style:italic;color:var(--sage)}}
@media print{{.ref-text{{display:block;position:static;width:auto;
 box-shadow:none;border:none;padding:.4rem 0}}}}
.trail-aside{{margin:1.4rem auto 0;padding-top:0;max-width:34rem;
 text-align:center;font-style:italic;color:var(--sage);
 font-size:.88rem;line-height:1.7;opacity:.85}}
.trail-aside a{{color:var(--sage);border-bottom:1px dotted var(--sage)}}
.trail-aside a:hover{{color:var(--lupine)}}
.safety{{background:var(--paper);border:1px solid var(--sage);
 border-left:4px solid var(--sage);padding:1.15rem 1.35rem;
 margin:1.4rem 0 2.2rem;border-radius:2px}}
.safety p{{margin:0 0 .7rem;font-size:1rem;line-height:1.7;color:var(--ink)}}
.safety p:last-child{{margin-bottom:0}}
.safety p:first-child{{font-weight:600;font-size:1.08rem;color:var(--green)}}
.safety a{{color:var(--green)}}
.jump{{margin:1.6rem 0 2rem;padding:1rem 1.2rem 1.1rem;background:var(--paper);border-left:3px solid var(--sage)}}
.jump-lead{{margin:0 0 .5rem;font-style:italic;color:var(--sage);font-weight:600}}
.jump ul{{list-style:none;margin:0;padding:0}}
.jump li{{margin:0;padding:.4rem 0;line-height:1.45}}
.jump a{{color:var(--green);text-decoration:none;border-bottom:1px dotted var(--sage)}}
.jump a:hover{{color:var(--lupine)}}
body.quick-exit h2[id]{{scroll-margin-top:4.5rem}}
.support{{margin:-.4rem 0 1.7rem;padding:.6rem .95rem;
 border-left:2px solid var(--tan);font-style:italic;color:var(--sage);
 font-size:.95rem;line-height:1.7}}
.support a{{color:var(--green)}}
.exitbar{{display:none}}
body.quick-exit .exitbar{{display:inline-flex;align-items:center;gap:.45rem;
 position:fixed;top:.85rem;right:.85rem;z-index:80;padding:.5rem 1.05rem;
 border-radius:2rem;background:var(--paper);border:1px solid var(--sage);
 font-family:Georgia,serif;font-size:.95rem;font-style:italic;
 color:var(--green);text-decoration:none;box-shadow:0 2px 8px rgba(0,0,0,.14)}}
body.quick-exit .exitbar:hover{{background:var(--sage);color:var(--cream)}}
@media (max-width:720px){{
  body.quick-exit .exitbar{{top:auto;bottom:.85rem;right:.85rem}}
}}
@media print{{.exitbar{{display:none !important}}}}
.btn-row{{text-align:center;margin:2rem 0 .8rem}}
.btn{{display:inline-block;padding:.65rem 1.5rem;border:1px solid var(--tan);
 border-radius:2rem;font-style:italic;font-size:1.05rem;color:var(--green);
 text-decoration:none;background:transparent}}
.btn:hover{{border-color:var(--lupine);color:var(--lupine)}}
.btn-note{{text-align:center;font-size:.88rem;color:var(--muted);
 opacity:.7;margin:0 0 1rem}}
p.refs{{font-style:italic;color:var(--sage);font-size:.98rem;
 margin:-.4rem 0 1.4rem;line-height:1.7}}
.pairs{{margin:2rem 0 1rem}}
.pair{{display:flex;flex-wrap:wrap;justify-content:center;align-items:baseline;
 gap:.65rem;margin:0 0 1.3rem}}
.pair span{{font-style:italic;color:var(--green);font-size:1.1rem}}
.pair-sprig{{width:1.9rem;height:1.15rem;color:var(--sage);opacity:.6;display:block}}
.wrap > h1{{text-align:center;clear:both;margin:1.5rem 0 1.2rem}}
blockquote.verse{{text-align:center;border:none;padding:0;
 margin:1.4rem auto;max-width:34rem;font-style:italic;color:var(--sage);
 font-size:1.15rem;line-height:1.75}}
blockquote.verse cite{{display:block;font-style:normal;font-size:1.05rem;
 opacity:.9;margin-top:1rem}}
.content-photo.beside + blockquote.verse{{display:flex;flex-direction:column;
 justify-content:center;min-height:19rem;margin-top:0}}
@media (max-width:700px){{
  .content-photo.beside + blockquote.verse{{display:block;min-height:0}}
}}
.flourish{{text-align:center;clear:both;margin:2.8rem 0 3.2rem;
 font-size:1.9rem;line-height:1.4;color:var(--green);letter-spacing:.01em}}
@media (max-width:700px){{.flourish{{font-size:1.5rem;margin:2rem 0 2.2rem}}}}
.content-photo.beside{{float:left;max-width:19rem;
 margin:.4rem 2.4rem 1.2rem 0;border:none}}
.content-photo.banner{{max-width:100%;width:100%;margin:2.5rem 0;border:none}}
h2{{clear:both}}
blockquote.verse + h2{{margin-top:1.6rem}}
.content-photo.banner + blockquote.verse{{margin-top:1rem;margin-bottom:.6rem}}
@media (max-width:700px){{
  .content-photo.beside{{float:none;max-width:14rem;margin:1rem auto}}
}}
.pair-and{{font-style:italic;color:var(--green);opacity:.8;font-size:1.1rem}}
#take-a-deeper-look,
#take-a-deeper-look + p{{text-align:center}}
@media (max-width:820px){{
  .cards,.cards.two{{grid-template-columns:1fr;gap:2rem}}
  .pair{{gap:.5rem}}
}}
.intro{{margin:1.5rem 0 2.5rem}}
.intro p{{margin:0 0 .9rem;line-height:1.85}}
.intro p:last-child{{margin-bottom:0}}
.lost{{text-align:center;padding:3rem 0 4rem}}
.lost h1{{font-size:2rem;font-weight:normal;margin:0 0 1rem}}
.lost p{{color:var(--muted);opacity:.8}}
.lost-links{{display:flex;gap:2rem;justify-content:center;margin-top:2.5rem}}
.lost-links a{{font-style:italic;font-size:1.1rem;text-decoration:none}}
.come-curious{{font-style:italic;margin-top:1rem}}
.paths{{display:flex;gap:2.5rem;flex-wrap:wrap;justify-content:center;margin:2.5rem 0 1rem}}
.paths a{{display:flex;flex-direction:column;align-items:center;gap:.7rem;
 text-decoration:none;font-style:italic;font-size:1.05rem;color:var(--green);
 width:11rem;text-align:center}}
.paths img{{width:8rem;height:8rem;object-fit:cover;object-position:center;
 border-radius:50%;border:1px solid var(--tan);display:block}}
.paths a[href="/why-button-of-silk/"] img{{object-position:64% 48%}}
.paths a[href="/your-guide/"] img{{object-position:center}}
.about-photo{{object-position:center 30%}}
.paths a:hover{{color:var(--lupine)}}
.paths a:hover img{{border-color:var(--lupine)}}
.about-footer p{{color:var(--muted);font-size:.95rem}}
.welcome-script{{font-family:"Great Vibes",cursive;font-size:4rem;color:var(--green);margin:0}}
.letter p{{margin:0 0 1rem}}
@media (max-width:600px){{
  .about-intro{{flex-direction:column;align-items:center;text-align:center}}
  .about-photo{{width:11rem;height:13rem}}
}}
.trail-wrap{{position:relative;display:inline-block}}
.trail-toggle{{display:inline-flex;align-items:center;gap:.55rem;
 background:transparent;border:1px solid var(--sage);padding:.6rem 1.1rem;border-radius:2rem;
 font-family:Georgia,serif;font-size:1.05rem;font-style:italic;color:var(--green);cursor:pointer}}
.trail-toggle:hover{{border-color:var(--lupine);color:var(--lupine)}}
.trail-panel{{position:absolute;top:calc(100% + .5rem);right:0;left:auto;
 transform:translateY(-8px);
 width:14rem;background:var(--paper);border:1px solid var(--tan);
 box-shadow:0 8px 24px rgba(0,0,0,.10);z-index:50;padding:1rem 1.2rem;
 display:flex;flex-direction:column;gap:.8rem;
 opacity:0;pointer-events:none;transition:opacity .18s ease,transform .18s ease}}
.trail-panel.open{{opacity:1;pointer-events:auto;transform:translateY(0)}}
.trail-panel a{{font-size:1.05rem;font-style:italic;color:var(--green);text-decoration:none}}
.trail-panel a:hover{{color:var(--lupine)}}
.trail-panel a.tp-saved{{padding-bottom:.8rem;margin-bottom:.1rem;
 border-bottom:1px solid var(--tan);line-height:1.45}}
blockquote{{margin:2rem 0;padding:1rem 1.5rem;border-left:3px solid var(--sage);
 color:var(--sage);font-style:italic;font-size:1.1rem}}
h3{{color:var(--green);font-weight:600;font-size:1.1rem;margin:1.8rem 0 .3rem}}
.wrap ul:not(.list){{margin:.5rem 0 1.5rem;padding-left:1.4rem}}
.wrap ul:not(.list) li{{margin-bottom:.4rem}}
.split{{display:grid;grid-template-columns:1fr 1fr;gap:2rem;align-items:start;margin-top:1.5rem}}
.split img{{width:100%;aspect-ratio:3/4;object-fit:cover;display:block}}
.split-menu h1{{margin-top:0}}
.split-menu ul{{list-style:none;padding:0;margin:1.5rem 0 0}}
.split-menu li{{padding:.9rem 0;border-bottom:1px solid var(--tan)}}
.split-menu li a{{font-size:1.35rem;text-decoration:none}}
.split-menu li a:hover{{color:var(--lupine)}}
.split-menu li.soon{{color:var(--muted);opacity:.55}}
.split-menu li.soon span{{font-size:1.35rem}}
.split-menu li.group > span{{font-size:1.35rem;color:var(--green)}}
.split-menu li.group .sub-list li a{{font-size:1.2rem;color:var(--green)}}
.split-menu li.group .sub-list li a:hover{{color:var(--lupine)}}
.split-menu .tag-small{{display:block;font-size:.95rem;font-style:italic;color:var(--sage);margin-top:.25rem}}
.split-menu .sub-list{{list-style:none;padding:0 0 0 1.2rem;margin:.5rem 0 0;border:none}}
.split-menu .sub-list li{{padding:.4rem 0 .4rem 1.9rem;border:none;position:relative}}
.split-menu .sub-list li::before{{content:"";position:absolute;left:0;top:.62rem;
 width:1.05rem;height:1.05rem;opacity:.55;
 background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cg fill='%233D6B80'%3E%3Cellipse cx='12' cy='5.8' rx='1.9' ry='3.7'/%3E%3Cellipse cx='12' cy='18.2' rx='1.9' ry='3.7'/%3E%3Cellipse cx='12' cy='5.8' rx='1.9' ry='3.7' transform='rotate(45 12 12)'/%3E%3Cellipse cx='12' cy='18.2' rx='1.9' ry='3.7' transform='rotate(45 12 12)'/%3E%3Cellipse cx='12' cy='5.8' rx='1.9' ry='3.7' transform='rotate(90 12 12)'/%3E%3Cellipse cx='12' cy='18.2' rx='1.9' ry='3.7' transform='rotate(90 12 12)'/%3E%3Cellipse cx='12' cy='5.8' rx='1.9' ry='3.7' transform='rotate(135 12 12)'/%3E%3Cellipse cx='12' cy='18.2' rx='1.9' ry='3.7' transform='rotate(135 12 12)'/%3E%3C/g%3E%3Ccircle cx='12' cy='12' r='2.4' fill='%231A2D1D'/%3E%3C/svg%3E") no-repeat center/contain}}
.split-menu .sub-list li:hover::before{{opacity:1}}
.split-menu .sub-list li a{{font-size:1.1rem;color:var(--sage)}}
.split-menu .sub-list li a:hover{{color:var(--lupine)}}
footer .foot-link{{color:inherit;text-decoration:none;
 border-bottom:1px dotted var(--tan)}}
footer .foot-link:hover{{color:var(--green);border-bottom-color:var(--lupine)}}
body.on-about .fl-about,body.on-guide .fl-guide{{
 pointer-events:none;border-bottom:none}}
footer .saved-link{{display:block;margin:0 auto 1.4rem;font-size:1.15rem;
 font-style:italic;color:var(--green);text-decoration:none;
 padding-bottom:.9rem;border-bottom:1px solid var(--tan);max-width:22rem}}
footer .saved-link:hover{{color:var(--lupine)}}
body.no-saved-link footer .saved-link{{display:none}}
.translation-note{{display:block;font-size:.72rem;font-style:italic;opacity:.65;
 margin:.6rem auto 0;max-width:34rem;line-height:1.55}}
.translation-note a{{color:inherit;text-decoration:underline}}
@media (max-width:640px){{
  .split{{grid-template-columns:1fr}}
  .split img{{aspect-ratio:16/9}}
}}
footer{{margin-top:2rem;padding-top:1.5rem;border-top:1px solid var(--tan);
 text-align:center;color:var(--sage);font-size:.85rem}}
@media print{{
  body{{background:#fff;color:#000;font-size:11pt;line-height:1.5}}
  body::before{{display:none}}
  .wrap{{max-width:100%;background:none;padding:0;border-radius:0}}
  body.prose .wrap,body.home .wrap,body.wide .wrap{{max-width:100%;
   padding-left:0;padding-right:0}}
  .menu-corner,.trail-wrap,.back,.new-here,.subscribe,.inbox-bridge,
  .walk,.strip,.hero,.paths,.enter,.podcast-links,.lost-links{{display:none}}
  header.site img{{max-width:11rem;filter:grayscale(1)}}
  a{{color:#000;text-decoration:none}}
  h1,h2,h3{{page-break-after:avoid;color:#000}}
  li,blockquote,.card{{page-break-inside:avoid}}
  details{{display:block}}
  details>summary{{display:none}}
  details>*{{display:block !important}}
  footer{{border-top:1px solid #999;color:#000;font-size:8pt;margin-top:2rem}}
  .translation-note{{opacity:1;max-width:100%}}
}}
{_dcss}</style>
</head>
<body class="{bodyclass}">
<a class="exitbar" href="https://www.google.com" rel="noopener">Quick exit &times;</a>
<div class="wrap">
<div class="menu-corner">
{nav}
</div>
<header class="site">
  <a href="/"><img src="/wordmark.png" alt="{html.escape(SITE_TITLE)}"></a>
  {f'<div class="tag">{html.escape(SITE_DESC)}</div>' if show_tag else ''}
  {f'<p class="home-verse">Therefore as you have received Christ Jesus the Lord, so walk in Him, having been firmly rooted and now being built up in Him and established in your faith, just as you were instructed, and overflowing with gratitude.<br>&mdash; Colossians 2:6-7</p>' if show_tag else ''}
</header>
{_dband}
{f'<p class="back"><a href="/">&larr; Home</a>' + ('' if back_link[1] == "/" else f' <span class="sep">&middot;</span> <a href="{back_link[1]}">{back_link[0].replace(chr(38) + "larr; ", "")}</a>') + '</p>' if back_link else ''}
{'<p class="new-here"><a href="/trailhead-guide/">New here? Start with the Trailhead Guide &rarr;</a></p>' if new_here else ''}
{content}
{_dfoot}
<footer><a class="saved-link" href="/reconciled-to-god/">What does it mean to be reconciled to God?</a><a class="foot-link fl-about" href="/about/">Button of Silk</a> &middot; <a class="foot-link fl-guide" href="/your-guide/">{html.escape(AUTHOR)}</a><span class="translation-note">Scripture quotations taken from the (NASB&reg;) New American Standard Bible&reg;, Copyright &copy; 1960, 1971, 1977, 1995, 2020 by The Lockman Foundation. Used by permission. All rights reserved. <a href="https://www.lockman.org" target="_blank" rel="noopener">www.Lockman.org</a></span></footer>
{after_footer}
</div>
<script>(function(){{var a=document.querySelector("audio[data-title]");if(a===null)return;if(("mediaSession" in navigator)===false)return;a.addEventListener("play",function(){{navigator.mediaSession.metadata=new MediaMetadata({{title:a.dataset.title,artist:a.dataset.scr,album:"Wandering Through God’s Word with Wonder",artwork:[{{src:"/cover.jpg",sizes:"3000x3000",type:"image/jpeg"}}]}});navigator.mediaSession.setActionHandler("seekbackward",function(){{a.currentTime=Math.max(0,a.currentTime-15);}});navigator.mediaSession.setActionHandler("seekforward",function(){{a.currentTime=Math.min(a.duration||1e9,a.currentTime+30);}});}});}})();</script>
<script>window.addEventListener("pageshow",function(e){{if(e.persisted){{window.scrollTo(0,0);}}}});</script>
<script>document.addEventListener("click",function(e){{var x=e.target.closest(".exitbar");if(x){{e.preventDefault();window.location.replace(x.href);}}}});</script>
<script>document.addEventListener("click",function(e){{var b=e.target.closest(".ref-open");document.querySelectorAll(".ref.open").forEach(function(o){{if(!b||o!==b.parentNode)o.classList.remove("open");}});if(b)b.parentNode.classList.toggle("open");}});</script>
</body>
</html>"""

def pretty(d):
    return datetime.strptime(d, "%Y-%m-%d").strftime("%B %-d, %Y")

def strip_page(title, crop, body_html, aspect=None):
    """Shared template for secondary pages: strip image + heading + content."""
    ratio_style = f"aspect-ratio:{aspect};" if aspect else ""
    return f"""<img class="strip" src="/hero.jpg" alt="An open Bible with a forest and stream growing from its pages" style="{ratio_style}object-position:center {crop}%">
<h1>{html.escape(title)}</h1>
{body_html}"""

# ---- Build ----------------------------------------------------------------
def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    if STATIC.exists():
        for f in STATIC.iterdir():
            if f.is_file():
                shutil.copy(f, OUT / f.name)

    today = datetime.now(ZoneInfo(TIMEZONE)).strftime("%Y-%m-%d")
    # --preview builds future-dated reflections too, so a page can be checked
    # before its publish date. Never commit the result — rebuild plainly first.
    if "--preview" in sys.argv:
        today = "9999-12-31"
        print("PREVIEW BUILD - future reflections included. "
              "Run 'python3 build.py' again before committing.")
    every = sorted((parse(p) for p in SRC.glob("*.md")),
                   key=lambda x: x["date"], reverse=True)
    items = [it for it in every if it["date"] <= today]
    waiting = len(every) - len(items)
    if waiting:
        print(f"{waiting} reflection(s) scheduled for later, holding.")
    if not items:
        print("No reflections found."); return

    for idx, it in enumerate(items):
        newer = items[idx - 1] if idx > 0 else None
        older = items[idx + 1] if idx + 1 < len(items) else None
        _prev = (f'<a class="prev" href="/{older["slug"]}/"><span class="dir">&larr; Previous</span><span class="ttl">{html.escape(older["scripture"])}</span></a>' if older else '<span></span>')
        _next = (f'<a class="next" href="/{newer["slug"]}/"><span class="dir">Next &rarr;</span><span class="ttl">{html.escape(newer["scripture"])}</span></a>' if newer else '<span></span>')
        _here = f'<span class="here">{html.escape(it["scripture"])}</span>'
        walk = f'<nav class="walk">{_prev}{_here}{_next}</nav>'
        themes = it.get("themes") or []
        chips = "".join(f"<span>{html.escape(t)}</span>" for t in themes)
        _aud = it.get("audio", "").strip()
        audio_html = (f'<audio controls preload="metadata" src="{AUDIO_BASE}/{_aud}" '
                      f'data-title="{html.escape(it["title"])}" '
                      f'data-scr="{html.escape(it["scripture"])}"></audio>'
                      if _aud else "")
        _sup = str(it.get("support", "")).lower() in ("true", "yes", "1")
        support_html = (f'<p class="support">{SUPPORT_TEXT}'
                        f'<a href="{SUPPORT_URL}">{SUPPORT_LINK}</a>.</p>'
                        if _sup else "")
        _also = it.get("alongside", "").strip()
        alongside_html = (f'<div class="alongside">{link_refs(html.escape(_also))}</div>'
                          if _also else "")
        _gfx = it.get("graphic", "").strip()
        _gfull = it.get("graphic_full", "").strip() or _gfx
        _galt = it.get("graphic_alt", "").strip() or it["title"]
        graphic_html = (
            f'<figure class="graphic">'
            f'<a href="/{html.escape(_gfull)}" target="_blank" rel="noopener">'
            f'<img src="/{html.escape(_gfx)}" alt="{html.escape(_galt)}" loading="lazy">'
            f'</a><figcaption>Open the full size graphic</figcaption></figure>'
            if _gfx else "")
        _tr = it.get("transcript", "").strip()
        transcript_html = (
            '<details><summary>Read the transcript instead</summary>'
            + "".join(f"<p>{html.escape(p)}</p>" for p in _tr.split("\n\n") if p.strip())
            + '</details>' if _tr else "")
        _fur = it.get("further", "").strip()
        _fparts = []
        for _chunk in _fur.split(";"):
            _chunk = _chunk.strip()
            if not _chunk:
                continue
            _fm = re.match(r"\[([^\]]+)\]\(([^)]+)\)$", _chunk)
            if _fm:
                _flab, _furl = _fm.groups()
                _fext = ' target="_blank" rel="noopener"' if _furl.startswith("http") else ""
                _fparts.append(f'<a href="{html.escape(_furl)}"{_fext}>{html.escape(_flab)}</a>')
            else:
                _fparts.append(html.escape(_chunk))
        further_html = ('<p class="further">If you want to keep going: '
                        + " &middot; ".join(_fparts) + "</p>") if _fparts else ""
        def render_body_block(block):
            block = block.strip()
            if block.startswith("@image["):
                m = re.match(r"@image\[([^\]]*)\]\(([^)]+)\)", block)
                if m:
                    alt, src = m.groups()
                    return (f'<img class="body-image" src="/{html.escape(src)}" '
                            f'alt="{html.escape(alt)}" loading="lazy">')
                return f"<p>{html.escape(block)}</p>"
            if block.startswith("@compare["):
                head = re.match(r"@compare\[([^\]]*)\]\n?(.*)", block, re.S)
                cols = [c.strip() for c in head.group(1).split("|")]
                rows_txt = head.group(2).strip()
                if rows_txt.endswith("@end"):
                    rows_txt = rows_txt[:-4].rstrip()
                rows = []
                for line in rows_txt.split("\n"):
                    if not line.strip():
                        continue
                    cells = [c.strip() for c in line.split("|")]
                    rows.append(cells)
                out = ['<div class="compare">']
                out.append('<div class="compare-row compare-head">')
                for c in cols:
                    out.append(f'<div class="compare-cell">{html.escape(c)}</div>')
                out.append('</div>')
                for cells in rows:
                    out.append('<div class="compare-row">')
                    for i, cell in enumerate(cells):
                        lbl = (f'<span class="compare-label">{html.escape(cols[i])}</span>'
                               if i > 0 and i < len(cols) else "")
                        out.append(f'<div class="compare-cell">{lbl}{html.escape(cell)}</div>')
                    out.append('</div>')
                out.append('</div>')
                return "".join(out)
            return f"<p>{html.escape(block)}</p>"
        body = "".join(render_body_block(p)
                       for p in it["body"].split("\n\n") if p.strip())
        it["body_plain"] = "\n\n".join(
            p for p in it["body"].split("\n\n")
            if p.strip() and not p.strip().startswith(("@image[", "@compare[")))
        content = f"""{_scene_marker(it)}<img class="strip" src="/hero.jpg" alt="An open Bible with a forest and stream growing from its pages">
<article>
<h1>{html.escape(it['title'])}</h1>
<div class="meta">{pretty(it['date'])} &middot; <span class="scripture">{link_refs(html.escape(it['scripture']))}</span></div>
{alongside_html}
{support_html}
{audio_html}
{body}
{graphic_html}
{transcript_html}
{further_html}
<div class="themes">{chips}</div>
</article>
<p class="saved-here"><a href="/reconciled-to-god/">What does it mean to be reconciled to God?</a></p>
{walk}
<p class="invite">I would love to hear from you.<a href="mailto:{EMAIL}">{EMAIL}</a></p>"""
        d = OUT / it["slug"]; d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(
            page(it["title"], content, it["body_plain"][:160], bodyclass="prose no-saved-link", back_link=("&larr; All Reflections", "/reflections/"), new_here=True), encoding="utf-8")

    home = """<div class="signs">
<svg class="vine" viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
<path d="M20 104 C80 166,175 172,246 140 S350 58,452 54 S606 84,668 122 S812 166,884 140 S975 108,1000 96" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/>
<path d="M196 160 q19 -19 32 1 q-19 15 -32 -1Z" fill="currentColor"/>
<path d="M436 50 q18 -19 32 0 q-18 15 -32 0Z" fill="currentColor"/>
</svg>
<svg class="vine-front" viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
<path d="M289.1 60.4 L290.5 60.1 L291.9 59.9 L293.3 59.8 L294.7 59.8 L296.1 60.0 L297.4 60.2 L298.7 60.6 L300.0 61.1 L301.3 61.6 L302.5 62.3 L303.7 63.1 L304.8 63.9 L305.8 64.8 L306.8 65.8 L307.8 66.9 L308.6 68.0 L309.4 69.2 L310.1 70.5 L310.7 71.7 L311.3 73.1 L311.8 74.4 L312.2 75.8 L312.5 77.2 L312.7 78.6 L312.9 80.0 L313.0 81.4 L313.0 82.8 L312.9 84.1 L312.7 85.5 L312.5 86.8 L312.2 88.1 L311.8 89.4 L311.4 90.6 L310.9 91.7 L310.4 92.8 L309.8 93.9 L309.1 94.8 L308.4 95.8 L307.7 96.6 L306.9 97.4 L306.1 98.1 L305.2 98.7 L304.4 99.3 L303.5 99.7 L302.6 100.1 L301.7 100.4 L300.8 100.7 L299.8 100.8 L298.9 100.9 L298.0 100.9 L297.1 100.8 L296.3 100.7 L295.4 100.5 L294.6 100.2 L293.8 99.9 L293.0 99.5 L292.3 99.0 L291.6 98.5 L290.9 97.9 L290.3 97.3 L289.7 96.7 L289.2 96.0 L288.7 95.2 L288.3 94.5 L287.9 93.7 L287.6 92.9 L287.3 92.1 L287.1 91.3 L286.9 90.5 L286.8 89.7 L286.7 88.9 L286.6 88.1 L286.7 87.3 L286.7 86.5 L286.8 85.7 L287.0 85.0 L287.1 84.3 L287.4 83.6 L287.6 82.9 L287.9 82.3 L288.2 81.7 L288.6 81.2 L289.0 80.7 L289.3 80.2 L289.8 79.8 L290.2 79.5 L290.6 79.1 L291.1 78.9 L291.5 78.6 L292.0 78.5 L292.4 78.3 L292.9 78.2 L293.3 78.2 L293.8 78.1 L294.2 78.2 L294.6 78.2 L295.0 78.3 L295.4 78.5 L295.8 78.6 L296.1 78.8 L296.4 79.0 L296.7 79.3 L297.0 79.6 L297.3 79.8 L297.5 80.1 L297.7 80.4 L297.9 80.8 L298.0 81.1 L298.1 81.4 L298.2 81.8" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
<path d="M946.9 124.6 L945.5 124.9 L944.1 125.1 L942.7 125.2 L941.3 125.2 L939.9 125.0 L938.6 124.8 L937.3 124.4 L936.0 123.9 L934.7 123.4 L933.5 122.7 L932.3 121.9 L931.2 121.1 L930.2 120.2 L929.2 119.2 L928.2 118.1 L927.4 117.0 L926.6 115.8 L925.9 114.5 L925.3 113.3 L924.7 111.9 L924.2 110.6 L923.8 109.2 L923.5 107.8 L923.3 106.4 L923.1 105.0 L923.0 103.6 L923.0 102.2 L923.1 100.9 L923.3 99.5 L923.5 98.2 L923.8 96.9 L924.2 95.6 L924.6 94.4 L925.1 93.3 L925.6 92.2 L926.2 91.1 L926.9 90.2 L927.6 89.2 L928.3 88.4 L929.1 87.6 L929.9 86.9 L930.8 86.3 L931.6 85.7 L932.5 85.3 L933.4 84.9 L934.3 84.6 L935.2 84.3 L936.2 84.2 L937.1 84.1 L938.0 84.1 L938.9 84.2 L939.7 84.3 L940.6 84.5 L941.4 84.8 L942.2 85.1 L943.0 85.5 L943.7 86.0 L944.4 86.5 L945.1 87.1 L945.7 87.7 L946.3 88.3 L946.8 89.0 L947.3 89.8 L947.7 90.5 L948.1 91.3 L948.4 92.1 L948.7 92.9 L948.9 93.7 L949.1 94.5 L949.2 95.3 L949.3 96.1 L949.4 96.9 L949.3 97.7 L949.3 98.5 L949.2 99.3 L949.0 100.0 L948.9 100.7 L948.6 101.4 L948.4 102.1 L948.1 102.7 L947.8 103.3 L947.4 103.8 L947.0 104.3 L946.7 104.8 L946.2 105.2 L945.8 105.5 L945.4 105.9 L944.9 106.1 L944.5 106.4 L944.0 106.5 L943.6 106.7 L943.1 106.8 L942.7 106.8 L942.2 106.9 L941.8 106.8 L941.4 106.8 L941.0 106.7 L940.6 106.5 L940.2 106.4 L939.9 106.2 L939.6 106.0 L939.3 105.7 L939.0 105.4 L938.7 105.2 L938.5 104.9 L938.3 104.6 L938.1 104.2 L938.0 103.9 L937.9 103.6 L937.8 103.2" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
<a class="sign first" href="/reconciled-to-god/"><span class="lab">Reconciled to God</span><span class="sub">what does it mean to be saved?</span></a>
<a class="sign" href="/reflections/"><span class="lab">Reflections</span><span class="sub">daily Scripture reflections</span></a>
<a class="sign" href="/exploring/"><span class="lab">Exploring</span><span class="sub">ways to go deeper</span></a>
</div>\n<div class="home-split">
<img class="hero" src="/hero.jpg" alt="An open Bible with a forest and stream growing from its pages">
<section class="welcome">
<p>Come slow down, open God&rsquo;s Word, and wonder with me. These reflections are an
invitation to linger in Scripture long enough to notice who God is, what He is saying,
and what He is drawing your attention to today. My desire is to walk alongside you as
you grow more comfortable opening the Bible for yourself, asking questions, following
the trails that make you pause, and carrying something from His Word with you into
the rest of your day.</p>
</section>
</div>
"""
    home = seasons.decorate_home(home)
    (OUT / "index.html").write_text(page(SITE_TITLE, home, bodyclass="home wide no-saved-link", show_tag=True), encoding="utf-8")

    l = items[0]
    _la = l.get("audio", "").strip()
    today_audio = (f'<audio controls preload="metadata" src="{AUDIO_BASE}/{_la}"></audio>'
                   if _la else '')
    arch = f"""<img class="strip" src="/hero.jpg" alt="An open Bible with a forest and stream growing from its pages">
<h1>Reflections</h1>
<div class="intro">
<p>These are my spoken reflections from my own time in Scripture &mdash; questions I
followed and glittery threads that caught my attention. Some days I wander, and some
days I sit in awe of who God is and what He has done.</p>
<p>My greatest prayer is that the reflections will invite you to open Scripture and
see what He has to show you as well.</p>
<p>If you want to listen along each day, you can find
<a href="/ways-to-wander/">the different ways to wander</a> here.</p>
</div>
<article class="today">
<h3><a href="/{l['slug']}/">{html.escape(l['title'])}</a></h3>
<div class="meta">{pretty(l['date'])} &middot; <span class="scripture">{html.escape(l['scripture'])}</span></div>
{today_audio}
</article>"""
    if len(items) > 1:
        arch += '<h2>Earlier reflections</h2>'
        arch += build_archive(items[1:])
    d = OUT / "reflections"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(page("Reflections", arch, bodyclass="home", back_link=("&larr; Home", "/"), new_here=True), encoding="utf-8")

    about_body = """<div class="orientation">
<p>Button of Silk is a place to slow down in Scripture through daily reflections
&mdash; what we notice when we linger there, rather than another item on the
to-do list.</p>
<p class="come-curious">Come curious: willing to learn, willing to notice what Scripture
has to show you. Even if it surprises you. Unsettles you. Or challenges you.</p>
</div>
<div class="paths">
<a href="/your-guide/">
  <img src="/hope-thumb.jpg" alt="">
  <span>Learn about your guide</span>
</a>
<a href="/why-button-of-silk/">
  <img src="/chrysalis.jpg" alt="">
  <span>Why Button of Silk?</span>
</a>
</div>"""
    notfound = """<div class="lost">
<h1>Lost wandering</h1>
<p>This page doesn&rsquo;t exist &mdash; or it has moved.</p>
<p class="lost-links"><a href="/">Home</a><a href="/reflections/">Reflections</a></p>
</div>"""
    (OUT / "404.html").write_text(
        page("Lost wandering", notfound, bodyclass="prose", noindex=True), encoding="utf-8")

    about = strip_page("About Button of Silk", 55, about_body)
    d = OUT / "about"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(page("About Button of Silk", about, bodyclass="prose on-about", back_link=("&larr; Home", "/")), encoding="utf-8")

    guide_body = f"""<div class="about-intro">
<img class="about-photo" src="/hope-photo.jpg" alt="A photo of Hope">
<p class="welcome-script">Welcome!</p>
</div>
<div class="letter">
<p>I'm a wife, mom, reader, question-asker, pattern-chaser, and most importantly, a woman
who loves Jesus and His Word. I tend to follow the glittery threads an idea presents,
notice connections, linger over things that make me wonder, and occasionally take much
longer to get through a book of the Bible than I ever planned.</p>
<p>Over the years, God has taught me that some of the sweetest places with Him are found
when we slow down long enough to notice what He is showing us.</p>
<p>I have been transformed by Jesus from the inside out, much like a monarch butterfly.
Who I once was is gone, and I&rsquo;m still learning what it looks like to live the
abundant life Jesus came to give us.</p>
</div>
<blockquote>Therefore, if anyone is in Christ, he is a new creature; the old things
passed away; behold, new things have come. &mdash; 2 Corinthians 5:17</blockquote>
<blockquote>The thief comes only to steal and kill and destroy; I came that they may
have life, and have it abundantly. &mdash; John 10:10</blockquote>
<div class="letter">
<p>I don&rsquo;t have all the answers, and I don&rsquo;t expect to. But I trust God to
keep teaching me as I spend time with Him. I simply love opening God&rsquo;s Word,
following the threads that make me pause, and inviting others to come wander with me.</p>
<p>If you&rsquo;d like some company while you do the same, you&rsquo;re very welcome here.</p>
</div>
<p class="signature">Hope</p>
<div class="about-footer">
<p>You can <a href="/reflections/">listen here</a>, <a href="/ways-to-wander/">have each new reflection come to you</a>, or write to me at
<a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
</div>"""
    guide = strip_page("Learn About Your Guide", 55, guide_body)
    d = OUT / "your-guide"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(page("Learn About Your Guide", guide, bodyclass="prose on-guide", back_link=("&larr; About", "/about/")), encoding="utf-8")

    podcast_body = """<p class="lead">If you&rsquo;d like to keep wandering with me, here are the
different ways you can listen or receive the reflections.</p>
<p class="podcast-links">
<a href="https://podcasts.apple.com/us/podcast/wandering-through-gods-word-with-wonder/id6802110750" target="_blank" rel="noopener">Apple Podcasts<svg class="leaf" viewBox="0 0 20 12" aria-hidden="true"><path d="M1 6 H13" stroke="currentColor" stroke-width="1.1" fill="none" stroke-linecap="round"/><ellipse cx="7" cy="3.4" rx="3.4" ry="1.8" transform="rotate(-24 7 3.4)" fill="currentColor" opacity=".85"/><ellipse cx="7" cy="8.6" rx="3.4" ry="1.8" transform="rotate(24 7 8.6)" fill="currentColor" opacity=".85"/></svg></a>
<a href="https://open.spotify.com/show/0348miqvVzowiYrzkywtW4" target="_blank" rel="noopener">Spotify<svg class="leaf" viewBox="0 0 20 12" aria-hidden="true"><path d="M1 6 H13" stroke="currentColor" stroke-width="1.1" fill="none" stroke-linecap="round"/><ellipse cx="7" cy="3.4" rx="3.4" ry="1.8" transform="rotate(-24 7 3.4)" fill="currentColor" opacity=".85"/><ellipse cx="7" cy="8.6" rx="3.4" ry="1.8" transform="rotate(24 7 8.6)" fill="currentColor" opacity=".85"/></svg></a>
</p>"""
    invite = (f'<p class="invite">However you wander, I would love to hear from you.'
              f'<a href="mailto:{EMAIL}">{EMAIL}</a></p>')
    podcast = strip_page("Ways to Wander", 100, podcast_body + SUBSCRIBE + invite, aspect="5/2")
    d = OUT / "ways-to-wander"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(page("Ways to Wander", podcast, bodyclass="prose ways", back_link=("&larr; Home", "/")), encoding="utf-8")

    resource_sections = ""
    resources_path = PAGES / "resources.md"
    if resources_path.exists():
        _rm = parse_simple_page(resources_path)
        resource_sections = "".join(
            f'<li><a href="/resources/#{a}">{html.escape(t)}</a></li>'
            for t, a in _rm.get("sections", []))

    exploration = """<div class="exp">
<img src="/hero.jpg" alt="An open Bible with a forest and stream growing from its pages">
<div>
<h1>Exploring</h1>
<p class="exploring-lead">Ways to go deeper &mdash; and where this wandering has gone so far.</p>
<div class="trail">
<svg viewBox="0 0 100 600" preserveAspectRatio="none" aria-hidden="true">
<path d="M29 38 C25.3 55.3,18.6 107.3,19 142 C19.4 176.7,30.4 211.3,30 246 C29.6 280.7,18.4 315.3,18 350 C17.6 384.7,27.9 420.0,29 454 C30.1 488.0,23.9 537.3,21 554" fill="none" stroke="#D8D4C6" stroke-width="7"
 stroke-linecap="round" stroke-dasharray="0.1 13" vector-effect="non-scaling-stroke"/>
</svg>
<a class="stop" href="/reconciled-to-god/" style="top:6.33%"><span class="dot" style="left:29%"></span><span class="tx" style="left:33%"><span class="nm">Reconciled to God</span><span class="ds">what it means to be saved</span></span></a>
<a class="stop" href="/trailhead-guide/" style="top:23.67%"><span class="dot" style="left:19%"></span><span class="tx" style="left:23%"><span class="nm">Trailhead Guide</span><span class="ds">foundations for reading Scripture</span></span></a>
<a class="stop" href="/soap/" style="top:41.00%"><span class="dot" style="left:30%"></span><span class="tx" style="left:34%"><span class="nm">How to SOAP</span><span class="ds">a simple way to study</span></span></a>
<a class="stop" href="/worship/" style="top:58.33%"><span class="dot" style="left:18%"></span><span class="tx" style="left:22%"><span class="nm">Worship</span><span class="ds">music to turn toward God with</span></span></a>
<a class="stop" href="/resources/" style="top:75.67%"><span class="dot" style="left:29%"></span><span class="tx" style="left:33%"><span class="nm">Resources</span><span class="ds">books and studies worth your time</span></span></a>
<a class="stop" href="/how-i-use-ai/" style="top:92.33%"><span class="dot" style="left:21%"></span><span class="tx" style="left:25%"><span class="nm">How I Use AI</span><span class="ds">what it does and does not do</span></span></a>
</div>
</div>
</div>"""
    exploring_aside = '<p class="trail-aside">If you are walking through abuse, or through authority that has been used against you, <a href="/safety-and-help/">there is help and a list of resources here</a>.</p>'
    d = OUT / "exploring"; d.mkdir(exist_ok=True)
    (d / "index.html").write_text(page("Exploring", exploration, bodyclass="home wide no-saved-link", back_link=("&larr; Home", "/"), after_footer=exploring_aside), encoding="utf-8")

    if PAGES.exists():
        for p in PAGES.glob("*.md"):
            meta = parse_simple_page(p)
            if meta.get("no_banner", "").lower() == "true":
                content = meta["body_html"]
            else:
                crop = meta.get("crop", "50")
                aspect = meta.get("aspect")
                content = strip_page(meta["title"], crop, meta["body_html"], aspect=aspect)
                content = _scene_marker(meta) + content
            d = OUT / meta["slug"]; d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(
                page(meta["title"], content,
                     bodyclass="prose"
                       + (" no-saved-link" if meta["slug"] in
                          ("reconciled-to-god", "scripture-list") else "")
                       + (" quick-exit" if
                       str(meta.get("quick_exit", "")).lower() in ("true", "yes", "1") else "")
                       + (" list-cols" if
                       str(meta.get("list_columns", "")).lower() in ("true", "yes", "1") else ""),
                     back_link=("&larr; " + meta.get("back_to", "Home"),
                                meta.get("back_url", "/")),
                     noindex=str(meta.get("noindex", "")).lower() in ("true", "yes", "1")), encoding="utf-8")

    write_feed(items)
    print(f"Built {len(items)} reflection(s) into public/")

BOOK_RE = re.compile(r"^((?:[1-3]\s+)?[A-Za-z]+(?:\s+[A-Za-z]+)*?)\s+(\d+)")


def book_chapter(ref):
    """Pull the book name and chapter number out of a Scripture reference."""
    m = BOOK_RE.match(ref.strip())
    if not m:
        return (ref.strip() or "Other", 0)
    return (m.group(1).strip(), int(m.group(2)))


def build_archive(rest):
    """Reflections grouped book > chapter, collapsed. Current book and
    chapter open so the page opens somewhere useful."""
    books = {}
    for it in rest:
        b, c = book_chapter(it["scripture"])
        books.setdefault(b, {}).setdefault(c, []).append(it)

    order = sorted(books, key=lambda b: max(i["date"] for i in
                   [x for ch in books[b].values() for x in ch]), reverse=True)

    out = ['<div class="archive">']
    for bi, b in enumerate(order):
        chapters = books[b]
        n = sum(len(v) for v in chapters.values())
        newest_ch = max(chapters, key=lambda c: max(i["date"] for i in chapters[c]))
        out.append(f'<details class="book"{" open" if bi == 0 else ""}>')
        out.append(f'<summary><span class="bk">{html.escape(b)}</span>'
                   f'<span class="count">{n}</span></summary>')
        for c in sorted(chapters):
            entries = sorted(chapters[c], key=lambda i: i["date"])
            openc = " open" if (bi == 0 and c == newest_ch) else ""
            _override = next((e.get("chapter_label", "").strip()
                              for e in entries if e.get("chapter_label", "").strip()), "")
            label = _override if _override else (f"{b} {c}" if c else b)
            out.append(f'<details class="chap"{openc}>')
            out.append(f'<summary>{html.escape(label)}'
                       f'<span class="count">{len(entries)}</span></summary>')
            out.append('<ul class="list">')
            for it in entries:
                out.append(f'<li><a href="/{it["slug"]}/">{html.escape(it["title"])}</a>'
                           f'<div class="sub">{pretty(it["date"])} &middot; '
                           f'{html.escape(it["scripture"])}</div></li>')
            out.append('</ul></details>')
        out.append('</details>')
    out.append('</div>')
    return "".join(out)


# ---- Podcast feed ---------------------------------------------------------
def write_feed(items):
    # Based on the newest reflection, not the clock, so feed.xml only changes
    # when content changes. A fresh timestamp every build guarantees a git
    # conflict between local builds and the scheduled Action.
    items = [i for i in items if i.get("audio")]
    _newest = max((i["date"] for i in items), default="1970-01-01")
    now = format_datetime(datetime.strptime(_newest, "%Y-%m-%d").replace(tzinfo=timezone.utc))
    e = html.escape
    x = [f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"
     xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"
     xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel>
<title>{e(SITE_TITLE)}</title>
<link>{SITE_URL}</link>
<description>{e(SITE_DESC)}</description>
<language>en-us</language>
<copyright>Scripture quotations taken from the (NASB) New American Standard Bible, Copyright 1960, 1971, 1977, 1995, 2020 by The Lockman Foundation. Used by permission. All rights reserved. www.Lockman.org</copyright>
<lastBuildDate>{now}</lastBuildDate>
<itunes:author>{e(SHOW_AUTHOR)}</itunes:author>
<itunes:summary>{e(SITE_DESC)}</itunes:summary>
<itunes:type>episodic</itunes:type>
<itunes:explicit>false</itunes:explicit>
<itunes:image href="{COVER}"/>
<itunes:category text="Religion &amp; Spirituality"><itunes:category text="Christianity"/></itunes:category>
<itunes:owner><itunes:name>{e(AUTHOR)}</itunes:name><itunes:email>{EMAIL}</itunes:email></itunes:owner>"""]

    for it in items:
        size = it.get("size", "0")
        dur  = it.get("duration", "")
        pub  = format_datetime(datetime.strptime(it["date"], "%Y-%m-%d")
                               .replace(tzinfo=timezone.utc))
        _supn = (f"\n\n{SUPPORT_TEXT}{SUPPORT_LINK} at {SITE_URL}{SUPPORT_URL}"
                 if str(it.get("support", "")).lower() in ("true", "yes", "1") else "")
        desc = (f"{it['scripture']} - {it.get('body_plain', it['body'])}{_supn}\n\n"
                "Scripture quotations taken from the (NASB) New American Standard Bible, "
                "Copyright 1960, 1971, 1977, 1995, 2020 by The Lockman Foundation. Used by "
                "permission. All rights reserved. www.Lockman.org")
        x.append(f"""<item>
<title>{e(it['title'])}</title>
<link>{SITE_URL}/{it['slug']}/</link>
<guid isPermaLink="true">{SITE_URL}/{it['slug']}/</guid>
<pubDate>{pub}</pubDate>
<description>{e(desc)}</description>
<itunes:summary>{e(desc)}</itunes:summary>
<itunes:duration>{dur}</itunes:duration>
<itunes:explicit>false</itunes:explicit>
<enclosure url="{AUDIO_BASE}/{it['audio']}" length="{size}" type="audio/mpeg"/>
</item>""")

    x.append("</channel></rss>")
    (OUT / "feed.xml").write_text("\n".join(x), encoding="utf-8")

if __name__ == "__main__":
    build()
