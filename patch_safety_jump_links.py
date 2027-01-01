#!/usr/bin/env python3
"""Adds a "skip to what you need" list of jump links to the top of the
Abuse, Safety, and Help page.

Changes two files:
  build.py                  - teaches the builder a new @jump[...] block + its styling
  pages/safety-and-help.md  - adds the @jump block right after the red-alert box

Run from the repo root:  python3 patch_safety_jump_links.py
(If you are also applying patch_lupine_accent.py, run that one first.)
"""
import sys

# ---------------------------------------------------------------- build.py
t = open("build.py", encoding="utf-8").read()
if '@jump[' in t:
    print("build.py already has @jump support, skipping it.")
else:
    # 1. the new block type, placed just before the @safety handler
    old = '        elif block.startswith("@safety"):\n'
    assert t.count(old) == 1, "@safety anchor not found exactly once"
    new_block = '''        elif block.startswith("@jump["):
            _jl = [x.strip() for x in block.split("\\n") if x.strip()]
            _jm = re.match(r"@jump\\[([^\\]]*)\\]", _jl[0])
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
'''
    t = t.replace(old, new_block + old)

    # 2. styling, placed right after the .safety link rule
    old = ".safety a{{color:var(--green)}}\n"
    assert t.count(old) == 1, ".safety a anchor not found exactly once"
    hover = "var(--lupine)" if "--lupine" in t else "var(--sage)"
    css = (
        ".jump{{margin:1.6rem 0 2rem;padding:1rem 1.2rem 1.1rem;background:var(--paper);"
        "border-left:3px solid var(--sage)}}\n"
        ".jump-lead{{margin:0 0 .5rem;font-style:italic;color:var(--sage);font-weight:600}}\n"
        ".jump ul{{list-style:none;margin:0;padding:0}}\n"
        ".jump li{{margin:0;padding:.4rem 0;line-height:1.45}}\n"
        ".jump a{{color:var(--green);text-decoration:none;border-bottom:1px dotted var(--sage)}}\n"
        ".jump a:hover{{color:" + hover + "}}\n"
        "body.quick-exit h2[id]{{scroll-margin-top:4.5rem}}\n"
    )
    t = t.replace(old, old + css)
    open("build.py", "w", encoding="utf-8").write(t)
    print("build.py updated.")

# ------------------------------------------------- pages/safety-and-help.md
P = "pages/safety-and-help.md"
p = open(P, encoding="utf-8").read()
if "@jump[" in p:
    print("Page already has the jump list, skipping it.")
else:
    anchor = "## I want to tell you one small part of my own story"
    assert p.count(anchor) == 1, "story heading not found exactly once"
    jump = """@jump[You do not have to read this in order. Start where you need to.]
I need help right now | #immediate-abuse-and-safety-support
I need to protect my phone, accounts, or legal options | #safety-technology-and-legal-information
I am looking for Christian counseling and healing support | #christian-counseling-and-healing-support
I am trying to help someone else | #for-churches-pastors-and-those-helping-someone
I want words for what I am living through | #name-it
I want to know if this is spiritual abuse | #what-is-spiritual-abuse
I want to know what to do next | #where-to-begin

"""
    p = p.replace(anchor, jump + anchor)
    open(P, "w", encoding="utf-8").write(p)
    print("Safety page updated.")
print("Done.")
