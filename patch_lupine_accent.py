#!/usr/bin/env python3
"""Adds Lupine Purple (#6B4FA3) as a small accent on buttonofsilk.org.

What it changes (build.py only):
  1. Adds two colors: --lupine (#6B4FA3) and --lavender (#B9A6DC)
  2. Every link/button hover that used to turn blue now turns lupine purple
     (EXCEPT the Quick Exit bar on the safety pages, which stays as it is)
  3. Highlighted text (selection) becomes lavender
  4. Keyboard focus ring becomes lupine purple

Run from the repo root:  python3 patch_lupine_accent.py
"""
import re, sys

PATH = "build.py"
t = open(PATH, encoding="utf-8").read()

if "--lupine" in t:
    sys.exit("Already patched (found --lupine). Nothing to do.")

# 1. colors
old = "--paper:#F7F3E8;"
assert t.count(old) == 1, "root color anchor not found exactly once"
t = t.replace(old, "--paper:#F7F3E8; --lupine:#6B4FA3; --lavender:#B9A6DC;")

# 3 + 4. selection and focus, right after the base link rule
old = "\na{{color:var(--green)}}\n"
assert t.count(old) == 1, "base link anchor not found exactly once"
t = t.replace(old, old +
    "::selection{{background:var(--lavender);color:var(--green)}}\n"
    "a:focus-visible,button:focus-visible,summary:focus-visible{{outline:2px solid var(--lupine);outline-offset:3px}}\n")

# 2. hover states: blue -> lupine, line by line, skipping Quick Exit
lines = t.split("\n"); n = 0
for i, ln in enumerate(lines):
    if ":hover" in ln and "var(--sage)" in ln and "exitbar" not in ln:
        lines[i] = ln.replace("var(--sage)", "var(--lupine)"); n += 1
assert n == 21, f"expected 21 hover lines, found {n}"
t = "\n".join(lines)

open(PATH, "w", encoding="utf-8").write(t)
print(f"Done. Updated {n} hover rules, added selection + focus styles.")
