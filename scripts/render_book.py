#!/usr/bin/env python3
"""Render book.json to book.pdf, per-page PNG previews, a contact sheet and report.txt.

  python render_book.py book.json -o out/            # whole book
  python render_book.py book.json -o out/ --pages 7  # refresh preview of page 7 only (PDF is rebuilt too)
"""
import argparse, calendar, hashlib, html, json, math, random, sys
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

SKILL = Path(__file__).resolve().parent.parent
THEMES = json.loads((SKILL / "assets" / "themes.json").read_text())
SIZES = {"A5": (148, 210), "A4": (210, 297)}
FONTS = {"Abril": [("abril-fatface-latin-400", 400)], "Playfair": [("playfair-display-latin-700", 700), ("playfair-display-latin-900", 900)],
         "Caveat": [("caveat-latin-600", 600)], "Elite": [("special-elite-latin-400", 400)], "Lora": [("lora-latin-400", 400)],
         "Poppins": [("poppins-latin-400", 400), ("poppins-latin-700", 700)],
         "Tamil": [("noto-sans-tamil-tamil-400", 400), ("noto-sans-tamil-tamil-700", 700)]}
E = lambda s: html.escape(str(s or ""))


class Ctx:
    def __init__(self, book, photos, cache, W, H):
        self.book, self.photos, self.cache, self.W, self.H = book, photos, cache, W, H
        self.low = []
        self.k = 1.0

    def src(self, ph, long_px):
        key = hashlib.md5(f"{ph['path']}|{long_px}|{Path(ph['path']).stat().st_mtime}".encode()).hexdigest()[:16]
        out = self.cache / f"{key}.jpg"
        if not out.exists():
            with Image.open(ph["path"]) as raw:
                im = ImageOps.exif_transpose(raw).convert("RGB")
            im.thumbnail((long_px, long_px), Image.LANCZOS)
            im.save(out, quality=92)
        return out.resolve().as_uri()


def img(c, pg, i, w, h, style="", cls="ph"):
    """A photo slot w x h mm, cropped around the focal point. page['adjust'][id] can override focal/zoom/bw."""
    pid = pg["photos"][i]
    ph = c.photos[pid]
    adj = pg.get("adjust", {}).get(pid, {})
    fx, fy = adj.get("focal", ph["focal"])
    zoom = adj.get("zoom", 1.0)
    fit = adj.get("fit", "cover")
    # effective print resolution after cropping
    scale = (max if fit == "cover" else min)(w / ph["width"], h / ph["height"]) * zoom * c.k
    dpi = 25.4 / scale
    if dpi < 150:
        c.low.append((pg["page"], pid, ph["file"], round(dpi)))
    long_px = min(max(ph["width"], ph["height"]), int(max(ph["width"], ph["height"]) * scale * 300 / 25.4) + 1)
    filt = "filter:grayscale(1) contrast(1.05);" if adj.get("bw") else ""
    return (f'<div class="{cls}" style="width:{w:.2f}mm;height:{h:.2f}mm;{style}"><img src="{c.src(ph, max(long_px, 300))}" '
            f'style="object-fit:{fit};object-position:{fx*100:.1f}% {fy*100:.1f}%;transform:scale({zoom});'
            f'transform-origin:{fx*100:.1f}% {fy*100:.1f}%;{filt}"></div>')


def at(x, y, inner, rot=0, z=1, extra=""):
    return f'<div style="position:absolute;left:{x:.2f}mm;top:{y:.2f}mm;transform:rotate({rot}deg);z-index:{z};{extra}">{inner}</div>'


def polaroid(c, pg, i, w, h, caption=""):
    b = max(2.0, w * 0.05)
    return (f'<div class="polaroid" style="padding:{b}mm {b}mm 0">{img(c, pg, i, w - 2*b, h - b - max(9, h*0.15))}'
            f'<div class="cap" style="height:{max(9, h*0.15):.1f}mm;font-size:{max(3.6, w*0.065):.1f}mm">{E(caption)}</div></div>')


def tape(x, y, rot):
    return at(x, y, '<div class="tape"></div>', rot, 9)


def capof(pg, i):
    caps = pg.get("captions") or []
    return caps[i] if i < len(caps) else ""


def justified(c, pg, idx, x, y, W, H, gap=1.6):
    """Fill a box with any number of photos: choose the row split that needs the least cropping."""
    ar = [c.photos[pg["photos"][i]]["width"] / c.photos[pg["photos"][i]]["height"] for i in idx]
    n, best = len(idx), None
    for rows in range(1, n + 1):
        target = sum(ar) / rows
        groups, cur, acc, done = [], [], 0.0, 0.0
        for k, r in enumerate(ar):
            cur.append(k); acc += r; done += r
            if len(groups) < rows - 1 and (done >= target * (len(groups) + 1) - r / 2 or n - k - 1 == rows - len(groups) - 1):
                groups.append(cur); cur, acc = [], 0.0
        if cur:
            groups.append(cur)
        hs = [(W - gap * (len(g) - 1)) / sum(ar[k] for k in g) for g in groups]
        total = sum(hs) + gap * (len(groups) - 1)
        score = abs(math.log(total / H))
        if best is None or score < best[0]:
            best = (score, groups, hs)
    _, groups, hs = best
    k_h = (H - gap * (len(groups) - 1)) / sum(hs)
    out, cy = [], y
    for g, h in zip(groups, hs):
        rh, cx, s = h * k_h, x, sum(ar[k] for k in g)
        for k in g:
            w = (W - gap * (len(g) - 1)) * ar[k] / s
            out.append(at(cx, cy, img(c, pg, idx[k], w, rh)))
            cx += w + gap
        cy += rh + gap
    return "".join(out)


def title_block(pg, y, W, size=11, sub=True):
    s = at(0, y, f'<div class="head fit" style="width:{W}mm;font-size:{size}mm;text-align:center">{E(pg.get("title"))}</div>', z=8)
    if sub and pg.get("subtitle"):
        s += at(0, y + size * 1.2, f'<div class="script" style="width:{W}mm;text-align:center;font-size:6.5mm;color:var(--accent)">{E(pg["subtitle"])}</div>', z=8)
    return s


def L_cover_newspaper(c, pg, W, H):
    m = W * 0.07
    iw = W - 2 * m
    ph_h = H * 0.47
    return ("<div class='sheet'></div>"
            + at(m, H*.045, f'<div class="body" style="width:{iw}mm;display:flex;justify-content:space-between;font-size:2.6mm"><span>SPECIAL EDITION</span><span>ONE COPY ONLY</span></div>')
            + at(m, H*.075, f'<div class="rule head" style="width:{iw}mm;font-size:{W*.075}mm">THE BIRTHDAY TIMES</div>')
            + at(m, H*.165, f'<div class="script fit" style="width:{iw}mm;font-size:{W*.075}mm;text-align:center">{E(pg.get("title"))},</div>')
            + at(m, H*.215, f'<div class="head fit" style="width:{iw}mm;font-size:{W*.15}mm;text-align:center;text-transform:uppercase">{E(pg.get("name"))}!</div>')
            + at(m, H*.335, img(c, pg, 0, iw, ph_h, "border:.4mm solid var(--ink)"))
            + tape(m - 5, H*.33, -35) + tape(W - m - 17, H*.335 + ph_h - 5, -35)
            + at(m, H*.335 + ph_h + 5, f'<div class="body cols" style="width:{iw}mm;font-size:2.9mm">{E(pg.get("subtitle"))}. Reports confirm that today belongs to {E(pg.get("name"))}. Witnesses mention loud laughter, too many photographs and plenty of cake. More inside.</div>'))


def L_cover_polaroid(c, pg, W, H):
    pw, ph = W * .74, H * .62
    return (at(W*.16, H*.19, f'<div class="card" style="width:{pw}mm;height:{ph}mm;background:var(--accent)"></div>', 7)
            + at(W*.13, H*.21, polaroid(c, pg, 0, pw, ph, pg.get("subtitle")), -3, 3) + tape(W*.38, H*.195, -4)
            + at(0, H*.05, f'<div class="head fit on-bg" style="width:{W}mm;font-size:{W*.1}mm;text-align:center">{E(pg.get("title"))}</div>')
            + at(0, H*.855, f'<div class="script fit on-bg" style="width:{W}mm;font-size:{W*.14}mm;text-align:center">{E(pg.get("name"))}</div>')
            + at(W*.8, H*.78, '<div class="deco" style="font-size:16mm">{deco}</div>', 12, 5))


def L_hero(c, pg, W, H):
    return (at(W*.07, H*.05, img(c, pg, 0, W*.86, H*.78, "border:2.4mm solid var(--paper);box-shadow:0 1.5mm 4mm #0004"), -1)
            + tape(W*.4, H*.035, 3)
            + at(0, H*.87, f'<div class="script fit on-bg" style="width:{W}mm;font-size:11mm;text-align:center">{E(pg.get("title") or capof(pg,0))}</div>'))


def L_polaroid_hero(c, pg, W, H):
    return (at(W*.11, H*.12, polaroid(c, pg, 0, W*.78, H*.7, capof(pg, 0)), 2.5) + tape(W*.4, H*.105, -3)
            + at(W*.08, H*.85, '<div class="deco" style="font-size:12mm">{deco}</div>', -15))


def L_player(c, pg, W, H):
    s = at(W*.1, H*.07, img(c, pg, 0, W*.8, W*.8, "border-radius:3mm"))
    y = H*.07 + W*.8 + 5
    return (s + at(W*.1, y, f'<div class="head on-bg fit" style="width:{W*.8}mm;font-size:7mm">{E(pg.get("subtitle"))}</div>')
            + at(W*.1, y+10, f'<div class="body on-bg" style="font-size:3.4mm">{E(pg.get("title"))}</div>')
            + at(W*.1, y+19, f'<div class="bar" style="width:{W*.8}mm"><i></i></div>')
            + at(0, y+24, f'<div class="on-bg" style="width:{W}mm;text-align:center;font-size:8mm;letter-spacing:6mm">⏮⏸⏭</div>'))


def L_duo(c, pg, W, H):
    out = ""
    for i, (x, y, r) in enumerate([(.07, .05, -3), (.25, .515, 3)]):
        out += at(W*x, H*y, polaroid(c, pg, i, W*.68, H*.435, capof(pg, i)), r, i+1) + tape(W*(x+.27), H*y - 3, -r)
    return out + at(W*.8, H*.2, '<div class="deco" style="font-size:12mm">{deco}</div>', 15) + at(W*.07, H*.74, '<div class="deco" style="font-size:10mm">{deco}</div>', -12)


def L_polaroid3(c, pg, W, H):
    spots = [(.05, .035, -6), (.43, .325, 5), (.09, .635, -3)]
    out = ""
    for i, (x, y, r) in enumerate(spots[:len(pg["photos"])]):
        out += at(W*x, H*y, polaroid(c, pg, i, W*.52, H*.33, capof(pg, i)), r, i+1) + tape(W*(x+.19), H*y - 2.5, r + 4)
    return (out + at(W*.7, H*.1, '<div class="deco" style="font-size:16mm">{deco}</div>', 14)
            + at(W*.74, H*.76, '<div class="deco" style="font-size:12mm">{deco}</div>', -14)
            + at(W*.1, H*.43, '<div class="deco" style="font-size:12mm">{deco}</div>', -8))


def L_filmstrip(c, pg, W, H):
    n = len(pg["photos"])
    sw, x = W*.66, W*.08
    fh = (H*.94) / n - 3
    out = at(x, 0, f'<div class="film" style="width:{sw}mm;height:{H}mm"></div>', -0, 0)
    for i in range(n):
        out += at(x + 8, H*.03 + i*(fh+3), img(c, pg, i, sw-16, fh), 0, 2)
    for i in range(n):
        out += at(x + sw + 2, H*.03 + i*(fh+3) + fh*.4, f'<div class="script on-bg" style="width:{W-x-sw-4}mm;font-size:5.4mm;text-align:center">{E(capof(pg,i))}</div>', -6)
    return out


def L_grid4(c, pg, W, H):
    g, m = 3, W*.07
    w, h = (W - 2*m - g)/2, (H*.82 - g)/2
    out = "".join(at(m + (i % 2)*(w+g), H*.05 + (i//2)*(h+g), img(c, pg, i, w, h, "border:1.6mm solid var(--paper)")) for i in range(4))
    return out + at(0, H*.9, f'<div class="script on-bg" style="width:{W}mm;font-size:8mm;text-align:center">{E(pg.get("title") or capof(pg,0))}</div>')


def L_scatter(c, pg, W, H):
    n = len(pg["photos"])
    rows = math.ceil(n/2)
    w, h = W*.47, (H*.94)/rows - 3
    h = min(h, w*1.45)
    top = (H - rows*(h+3))/2
    rng = random.Random(pg["page"])
    out = ""
    for i in range(n):
        x = W*.025 + (i % 2)*W*.48 if not (n % 2 and i == n-1) else (W-w)/2
        y = top + (i//2)*(h+3)
        r = rng.uniform(-4.5, 4.5)
        out += at(x, y, polaroid(c, pg, i, w, h, capof(pg, i)), r, i+1) + tape(x + w*.33, y-2, -r*2)
    return out


def L_collage(c, pg, W, H):
    return (justified(c, pg, list(range(len(pg["photos"]))), W*.05, H*.04, W*.9, H*.84)
            + at(0, H*.905, f'<div class="script on-bg" style="width:{W}mm;font-size:8mm;text-align:center">{E(pg.get("title") or capof(pg,0))}</div>'))


def L_friend(c, pg, W, H):
    n = len(pg["photos"])
    out = "<div class='sheet inset'></div>" + title_block(pg, H*.055, W, 13)
    x, y, w, h = W*.1, H*.23, W*.8, H*.69
    if n == 1:
        out += at(x, y, polaroid(c, pg, 0, w, h, capof(pg, 0)), -1.5) + tape(W*.4, y-3, 4)
    elif n == 2:
        for i in range(2):
            out += at(x + i*w*.16, y + i*h*.5, polaroid(c, pg, i, w*.84, h*.49, capof(pg, i)), -3 if i == 0 else 3, i+1)
    elif n == 3:
        out += justified(c, pg, [0], x, y, w, h*.58) + justified(c, pg, [1, 2], x, y + h*.58 + 2, w, h*.42 - 2)
    else:
        out += justified(c, pg, list(range(n)), x, y, w, h)
    return out + at(W*.82, H*.045, '<div class="deco" style="font-size:9mm">{deco}</div>', 15, 9)


def L_group(c, pg, W, H):
    return (justified(c, pg, list(range(len(pg["photos"]))), 3, H*.14, W-6, H*.86-3, 1.2)
            + at(0, H*.025, f'<div class="head fit on-bg" style="width:{W}mm;font-size:12mm;text-align:center;text-transform:uppercase">{E(pg.get("title"))}</div>'))


def L_letter(c, pg, W, H):
    return (f"<div class='sheet inset lined'></div>"
            + at(W*.12, H*.11, f'<div class="head fit" style="width:{W*.76}mm;font-size:10mm">{E(pg.get("title"))}</div>')
            + at(W*.12, H*.23, f'<div class="script textbox" style="width:{W*.76}mm;height:{H*.58}mm;font-size:6.4mm;line-height:1.35">{E(pg.get("text"))}</div>')
            + at(W*.12, H*.83, f'<div class="script" style="width:{W*.76}mm;text-align:right;font-size:7mm;color:var(--accent)">{E(pg.get("sign"))}</div>')
            + tape(W*.4, H*.045, -3) + at(W*.1, H*.85, '<div class="deco" style="font-size:11mm">{deco}</div>', -12))


def L_quote(c, pg, W, H):
    return ("<div class='sheet inset'></div>"
            + at(W*.14, H*.3, f'<div class="head" style="width:{W*.72}mm;font-size:11mm;text-align:center">{E(pg.get("title"))}</div>')
            + at(W*.14, H*.48, f'<div class="script textbox" style="width:{W*.72}mm;height:{H*.3}mm;font-size:7mm;text-align:center">{E(pg.get("text"))}</div>')
            + at(0, H*.18, f'<div class="deco" style="width:{W}mm;text-align:center;font-size:14mm">{{deco}}</div>'))


def L_calendar(c, pg, W, H):
    y, m, d = pg["year"], pg["month"], pg["day"]
    cells = "".join(f"<b>{x}</b>" for x in "MTWTFSS")
    for wk in calendar.monthcalendar(y, m):
        cells += "".join(f'<span class="{"mark" if v == d else ""}">{v or ""}</span>' for v in wk)
    out = ("<div class='sheet inset'></div>"
           + at(W*.12, H*.08, f'<div class="head" style="width:{W*.76}mm;text-align:center;font-size:11mm">{calendar.month_name[m]} {y}</div>')
           + at(W*.12, H*.2, f'<div class="cal body" style="width:{W*.76}mm">{cells}</div>'))
    if pg["photos"]:
        out += at(W*.22, H*.56, polaroid(c, pg, 0, W*.56, H*.37, pg.get("title")), -3)
    else:
        out += at(0, H*.7, f'<div class="script" style="width:{W}mm;text-align:center;font-size:11mm;color:var(--accent)">{E(pg.get("title"))}</div>')
    return out


def L_closing(c, pg, W, H):
    return (at(0, H*.28, f'<div class="deco" style="width:{W}mm;text-align:center;font-size:22mm">{{deco}}</div>')
            + at(W*.1, H*.45, f'<div class="head on-bg" style="width:{W*.8}mm;text-align:center;font-size:11mm">{E(pg.get("title"))}</div>')
            + at(0, H*.68, f'<div class="script on-bg" style="width:{W}mm;text-align:center;font-size:8mm">{E(pg.get("subtitle"))}</div>'))


LAYOUTS = {"cover-newspaper": (L_cover_newspaper, 1, 1), "cover-polaroid": (L_cover_polaroid, 1, 1), "hero": (L_hero, 1, 1),
           "polaroid-hero": (L_polaroid_hero, 1, 1), "player": (L_player, 1, 1), "duo": (L_duo, 2, 2), "polaroid3": (L_polaroid3, 3, 3),
           "filmstrip": (L_filmstrip, 2, 4), "grid4": (L_grid4, 4, 4), "scatter": (L_scatter, 3, 6), "collage": (L_collage, 2, 30),
           "friend": (L_friend, 1, 12), "group": (L_group, 1, 40), "letter": (L_letter, 0, 0), "quote": (L_quote, 0, 0),
           "calendar": (L_calendar, 0, 1), "closing": (L_closing, 0, 0)}


def css(th, W, H):
    faces = ""
    for fam, files in FONTS.items():
        for stem, wt in files:
            faces += f"@font-face{{font-family:{fam};font-weight:{wt};src:url('{(SKILL/'assets'/'fonts'/(stem+'-normal.woff2')).as_uri()}')}}"
    tex = {"grain": "radial-gradient(#0000000d .25mm,transparent .3mm) 0 0/1.7mm 1.9mm",
           "petals": "radial-gradient(circle,#ffffff99 1mm,transparent 1.3mm) 0 0/17mm 23mm",
           "grid": "linear-gradient(#0001 .2mm,transparent .2mm) 0 0/7mm 7mm,linear-gradient(90deg,#0001 .2mm,transparent .2mm) 0 0/7mm 7mm",
           "none": "none"}[th["texture"]]
    tex = f"{tex}," if tex != "none" else ""
    dark_bg = int(th["bg"][1:3], 16)*.3 + int(th["bg"][3:5], 16)*.59 + int(th["bg"][5:7], 16)*.11 < 128
    on_bg = th["paper"] if dark_bg else th["ink"]
    return faces + f"""
:root{{--bg:{th['bg']};--paper:{th['paper']};--ink:{th['ink']};--accent:{th['accent']};--accent2:{th['accent2']};--dark:{th['dark']}}}
@page{{size:{W}mm {H}mm;margin:0}} *{{margin:0;padding:0;box-sizing:border-box}}
body{{-webkit-print-color-adjust:exact;print-color-adjust:exact;color:var(--ink)}}
.page{{width:{W}mm;height:{H}mm;position:relative;overflow:hidden;page-break-after:always;background:{tex}var(--bg)}}
.head{{font-family:{th['head']},Tamil,serif;font-weight:700;line-height:1.1}} .script{{font-family:{th['script']},Tamil,cursive;white-space:pre-wrap}}
.body{{font-family:{th['body']},Tamil,serif;line-height:1.4}} .on-bg{{color:{on_bg}}} .fit{{white-space:nowrap}}
.deco{{color:{th['accent2'] if dark_bg else th['accent']};line-height:1;font-family:'DejaVu Sans',sans-serif}}
.ph{{overflow:hidden;background:#ccc}} .ph img{{width:100%;height:100%;display:block}}
.polaroid{{background:#fffdf8;box-shadow:0 1.2mm 3.5mm #0005;color:#2b2420}}
.cap{{font-family:{th['script']},Tamil,cursive;display:flex;align-items:center;justify-content:center;white-space:nowrap;overflow:hidden}}
.tape{{width:22mm;height:6mm;background:{th['accent2']}99}}
.card{{box-shadow:0 1mm 3mm #0004}}
.sheet{{position:absolute;inset:0;background:{tex}var(--paper)}} .sheet.inset{{inset:5mm;box-shadow:0 1mm 4mm #0005}}
.sheet.lined{{background:repeating-linear-gradient(transparent 0 8.4mm,#0000001a 8.4mm 8.6mm),var(--paper)}}
.rule{{border-top:.8mm double var(--ink);border-bottom:.8mm double var(--ink);text-align:center;padding:1.5mm 0;white-space:nowrap}}
.cols{{column-count:2;column-gap:4mm;column-rule:.2mm solid var(--ink);text-align:justify}}
.film{{background:repeating-linear-gradient(transparent 0 3mm,var(--paper) 3mm 6.5mm,transparent 6.5mm 9mm) 2.2mm 0/3.6mm 100% no-repeat,repeating-linear-gradient(transparent 0 3mm,var(--paper) 3mm 6.5mm,transparent 6.5mm 9mm) calc(100% - 2.2mm) 0/3.6mm 100% no-repeat,#151311}}
.bar{{height:1.2mm;background:#8886;border-radius:1mm}} .bar i{{display:block;width:62%;height:100%;background:var(--accent2)}}
.cal{{display:grid;grid-template-columns:repeat(7,1fr);gap:1.5mm;text-align:center;font-size:4mm}}
.cal span{{padding:1.3mm 0}} .cal .mark{{background:var(--accent);color:#fff;border-radius:50%}}
.textbox{{overflow:hidden}}
"""


FIT_JS = """() => { const bad=[];
 document.querySelectorAll('.fit,.rule').forEach(e=>{let s=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>e.clientWidth+1&&s>8){s-=1;e.style.fontSize=s+'px'}});
 document.querySelectorAll('.cap').forEach(e=>{let s=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>e.clientWidth+1&&s>8){s-=1;e.style.fontSize=s+'px'}});
 document.querySelectorAll('.textbox').forEach(e=>{let s=parseFloat(getComputedStyle(e).fontSize);const o=s;while(e.scrollHeight>e.clientHeight+1&&s>o*0.7){s-=1;e.style.fontSize=s+'px'}
   if(e.scrollHeight>e.clientHeight+1) bad.push(+e.closest('.page').dataset.n)});
 return bad}"""


def validate(book, photos):
    errs = []
    for pg in book["pages"]:
        if pg["layout"] not in LAYOUTS:
            errs.append(f"page {pg['page']}: unknown layout '{pg['layout']}'"); continue
        _, lo, hi = LAYOUTS[pg["layout"]]
        if not lo <= len(pg["photos"]) <= hi:
            errs.append(f"page {pg['page']}: '{pg['layout']}' takes {lo}-{hi} photos, got {len(pg['photos'])}")
        for pid in pg["photos"]:
            if pid not in photos:
                errs.append(f"page {pg['page']}: unknown photo id {pid}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("book")
    ap.add_argument("-o", "--out", default="out")
    ap.add_argument("--pages", help="comma separated page numbers whose previews to refresh")
    a = ap.parse_args()
    book = json.loads(Path(a.book).read_text())
    data = json.loads(Path(book["photos_file"]).read_text())
    photos = {p["id"]: p for p in data["photos"]}
    for i, pg in enumerate(book["pages"], 1):
        pg["page"] = i
    errs = validate(book, photos)
    if errs:
        sys.exit("Fix book.json first:\n  " + "\n  ".join(errs))
    out = Path(a.out).resolve(); cache = out / "cache"; prev = out / "pages"
    cache.mkdir(parents=True, exist_ok=True); prev.mkdir(exist_ok=True)
    tw, th_ = SIZES[book.get("size", "A5")]
    bleed = float(book.get("bleed_mm", 0))
    PW, PH = tw + 2*bleed, th_ + 2*bleed
    # layouts are designed on an A5 grid and scaled up for larger sizes (same proportions)
    DW, DH = SIZES["A5"]
    k = tw / DW
    c = Ctx(book, photos, cache, DW, DH)
    c.k = k
    body = ""
    for pg in book["pages"]:
        th = dict(THEMES[pg.get("theme", book["theme"])])
        fn = LAYOUTS[pg["layout"]][0]
        inner = fn(c, pg, DW, DH).replace("{deco}", th["deco"])
        # backgrounds extend into the bleed; content stays in trim coordinates
        inner = inner.replace("class='sheet'", f"class='sheet' style='inset:-{bleed/k:.3f}mm'")
        body += f'<section class="page" data-n="{pg["page"]}"><div style="position:absolute;left:{bleed}mm;top:{bleed}mm;width:{DW}mm;height:{DH}mm;transform:scale({k:.5f});transform-origin:0 0">{inner}</div></section>'
    doc = f"<!doctype html><meta charset='utf-8'><style>{css(THEMES[book['theme']], PW, PH)}</style><body>{body}</body>"
    (out / "book.html").write_text(doc)
    from playwright.sync_api import sync_playwright
    want = {int(x) for x in a.pages.split(",")} if a.pages else None
    with sync_playwright() as p:
        br = p.chromium.launch()
        page = br.new_page(viewport={"width": round(PW*96/25.4), "height": round(PH*96/25.4)}, device_scale_factor=1.6)
        page.goto((out / "book.html").as_uri(), wait_until="load", timeout=0)
        page.evaluate("document.fonts.ready.then(()=>Promise.all([...document.images].map(i=>i.decode().catch(()=>{}))))")
        overflow = page.evaluate(FIT_JS)
        page.pdf(path=str(out / "book.pdf"), width=f"{PW}mm", height=f"{PH}mm", print_background=True)
        if not want:
            for old in prev.glob("page-*.png"):
                old.unlink()
        for el in page.query_selector_all(".page"):
            n = int(el.get_attribute("data-n"))
            if want is None or n in want:
                el.screenshot(path=str(prev / f"page-{n:03d}.png"))
        br.close()
    shots = sorted(prev.glob("page-*.png"))
    cols = 5
    tws = 240
    ths = round(tws * PH / PW)
    sheets = []
    for s in range(0, len(shots), 20):
        part = shots[s:s+20]
        sheet = Image.new("RGB", (cols*(tws+14)+14, math.ceil(len(part)/cols)*(ths+34)+14), "#777")
        d = ImageDraw.Draw(sheet)
        for i, f in enumerate(part):
            x, y = 14 + (i % cols)*(tws+14), 14 + (i//cols)*(ths+34)
            sheet.paste(Image.open(f).resize((tws, ths), Image.LANCZOS), (x, y))
            d.text((x, y+ths+5), f"page {int(f.stem.split('-')[1])}", fill="white")
        name = out / f"contact-sheet-{s//20+1}.jpg"
        sheet.save(name, quality=88); sheets.append(name.name)
    placed = {i for pg in book["pages"] for i in pg["photos"]}
    unused = [p for p in data["photos"] if not p["duplicate_of"] and p["id"] not in placed]
    rep = [f"Pages: {len(book['pages'])}   Size: {book.get('size','A5')} + {bleed} mm bleed",
           f"Photos placed: {len(placed)}   Unused: {len(unused)}"]
    rep += [f"  unused: {p['id']} {p['file']}" for p in unused]
    rep += [f"LOW RESOLUTION page {a_} {b} {f}: about {d_} dpi (150+ advised, 300 ideal)" for a_, b, f, d_ in c.low]
    rep += [f"TEXT TOO LONG on page {n}: shorten it" for n in overflow]
    rep += [f"PLACEHOLDER TEXT on page {pg['page']}: write the message before printing" for pg in book["pages"]
            if str(pg.get("text", "")).startswith("Write a memory")]
    if len(book["pages"]) % 4:
        rep.append("Note: page count is not a multiple of 4 (matters only for folded, stapled booklets).")
    (out / "report.txt").write_text("\n".join(rep) + "\n")
    print("\n".join(rep))
    print("Wrote", out / "book.pdf", "|", ", ".join(sheets))


if __name__ == "__main__":
    main()
