#!/usr/bin/env python3
"""Move the website address up under the photo and make it a visible pill.

Run from the repo folder:   python3 patch_social_url.py
Safe to run twice.
"""
from pathlib import Path

p = Path("make_social.py")
t = p.read_text(encoding="utf-8")

if "SAFE_BOTTOM" in t:
    print("Already patched. Nothing to do.")
    raise SystemExit

def swap(old, new):
    global t
    assert t.count(old) == 1, f"anchor not found exactly once:\n{old}"
    t = t.replace(old, new)

# 1. safe-zone constant
swap('SITE  ="buttonofsilk.org"\n',
     'SITE  ="buttonofsilk.org"\n'
     'SAFE_BOTTOM=0.80      # phone apps cover roughly the bottom fifth; keep the address above this line\n')


# 3. layout: reserve room for the address under the photo, above the safe line
swap('''    # keep the site name inside the safe zone; phone UI covers the bottom strip
    n_top   = H - int(H*0.026) - len(nl)*lhn
    url_y   = n_top - int(H*0.018) - ws
    gap     = int(H*0.034)
    avail   = url_y - int(H*0.030) - (top_pad + head_h + gap)
''','''    # the address sits right under the photo, above the strip that phone UI covers
    n_top   = H - int(H*0.026) - len(nl)*lhn
    gap     = int(H*0.034)
    us      = int(W*0.040)
    fu      = serif(us)
    pill_h  = int(us*1.75)
    pill_px = int(us*0.90)
    overlap = int(pill_h*0.40)     # the address sits on the photo's bottom edge like a label
    avail   = int(H*SAFE_BOTTOM) - (pill_h - overlap) - (top_pad + head_h + gap)
''')

# 4. where the pill goes
swap('    photo_bottom = py + phh\n',
     '    photo_bottom = py + phh\n'
     '    pill_y = photo_bottom - overlap\n')

# 5. draw the pill instead of the small line of text
swap('    d.text((W//2, url_y), SITE, font=fw, fill=GREEN, anchor="ma")\n',
     '''    tw = d.textlength(SITE, font=fu)
    pw2 = int(tw + 2*pill_px); x0 = (W - pw2)//2
    d.rounded_rectangle([x0, pill_y, x0+pw2, pill_y+pill_h], radius=pill_h//2,
                        fill=(251,249,242), outline=SAGE, width=2)
    d.text((W//2, pill_y + pill_h//2), SITE, font=fu, fill=GREEN, anchor="mm")
''')


# 6. header: clear the strip where phone apps put the clock, username, audio line and search icon
swap('    top_pad = int(H*0.048)\n',
     '    top_pad = int(H*0.092)   # phone apps cover the very top (clock, username, audio, search icon)\n')
swap('ts, gs, ss, ws = int(W*0.072), int(W*0.045), int(W*0.030), int(W*0.028)',
     'ts, gs, ss, ws = int(W*0.066), int(W*0.045), int(W*0.030), int(W*0.028)')

p.write_text(t, encoding="utf-8")
print("Done. The website address now sits under the photo, and the title block is clear of the phone-app bars.")
print("Try it:  python3 make_social.py reflections/<any-reflection>.md")
