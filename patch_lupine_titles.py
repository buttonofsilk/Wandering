#!/usr/bin/env python3
"""Second round of purple: titles and the last few links that turned green on hover.

Needs patch_lupine_accent.py to have been run first (it defines --lupine).
Run from the repo root:  python3 patch_lupine_titles.py
"""
import sys
t = open("build.py", encoding="utf-8").read()
if "--lupine" not in t:
    sys.exit("Run patch_lupine_accent.py first (this one builds on it).")

swaps = [
 # reflection titles on the home page and in the lists: now purple AND underlined
 ("ul.list a:hover{{text-decoration:underline}}", "ul.list a:hover{{color:var(--lupine);text-decoration:underline}}"),
 (".today h3 a:hover{{text-decoration:underline}}", ".today h3 a:hover{{color:var(--lupine);text-decoration:underline}}"),
 # links that used to go green on hover
 (".further a:hover{{color:var(--green)}}", ".further a:hover{{color:var(--lupine)}}"),
 (".enter a:hover .sprig{{color:var(--green)}}", ".enter a:hover .sprig{{color:var(--lupine)}}"),
 (".back a:hover{{color:var(--green)}}", ".back a:hover{{color:var(--lupine)}}"),
 (".podcast-links a:hover .leaf{{color:var(--green);opacity:1}}", ".podcast-links a:hover .leaf{{color:var(--lupine);opacity:1}}"),
 (".ref-open:hover{{color:var(--green)}}", ".ref-open:hover{{color:var(--lupine)}}"),
 (".trail-aside a:hover{{color:var(--green)}}", ".trail-aside a:hover{{color:var(--lupine)}}"),
 (".split-menu .sub-list li a:hover{{color:var(--green)}}", ".split-menu .sub-list li a:hover{{color:var(--lupine)}}"),
 ("footer .saved-link:hover{{color:var(--green)}}", "footer .saved-link:hover{{color:var(--lupine)}}"),
]
done = 0
for old, new in swaps:
    if new in t:
        continue
    assert t.count(old) == 1, f"could not find exactly once: {old}"
    t = t.replace(old, new); done += 1
open("build.py", "w", encoding="utf-8").write(t)
print(f"Done. Updated {done} more hover rules." if done else "Already patched. Nothing to do.")
