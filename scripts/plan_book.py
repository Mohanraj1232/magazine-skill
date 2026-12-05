#!/usr/bin/env python3
"""Turn photos.json into book.json. The page count grows with the number of photos.

  python plan_book.py photos.json -o book.json --name "Asha" --theme retro \
      --relationship friendship --density balanced --birthday 2027-03-14
"""
import argparse, json, math, random, datetime as dt
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
THEMES = json.loads((SKILL / "assets" / "themes.json").read_text())

# average photos per ordinary page
DENSITY = {"airy": [1, 2, 3, 2, 1, 3], "balanced": [3, 1, 4, 3, 2, 6, 3, 4], "packed": [6, 4, 9, 3, 6, 12, 4]}
PERSON_MAX = {"airy": 3, "balanced": 4, "packed": 8}

TEXT = {
    "friendship": {"cover": "Happy Birthday", "tag": "a little book of us", "person": "with {n}",
                   "letter": "Dear {n},\n\nSome people walk into our lives and make ordinary days worth remembering. This little book is a few of those days.\n\nHappy birthday!",
                   "close": "To many more memories", "caps": ["good days", "no filter needed", "this one stays", "pure chaos", "remember this?", "favourite people"]},
    "love": {"cover": "Happy Birthday", "tag": "to my favourite person", "person": "{n} with {p}",
             "letter": "Dear {n},\n\nEvery page here is a moment I would live again. Thank you for being in all of them.\n\nHappy birthday!",
             "close": "Still choosing you", "caps": ["us", "that smile", "my favourite view", "this day", "always", "you and me"]},
    "family": {"cover": "Happy Birthday", "tag": "from all of us at home", "person": "with {n}",
               "letter": "Dear {n},\n\nHome is a collection of small moments. Here are some of ours.\n\nHappy birthday!",
               "close": "Love, from home", "caps": ["home", "together", "the good old days", "family time", "so proud", "our favourite"]},
    "siblings": {"cover": "Happy Birthday", "tag": "partners in crime since day one", "person": "with {n}",
                 "letter": "Dear {n},\n\nWe fight, we laugh, we share everything except the TV remote. I would not trade it.\n\nHappy birthday!",
                 "close": "Stuck with me forever", "caps": ["partners in crime", "who started it?", "truce day", "double trouble", "same team", "classic"]},
    "cousins": {"cover": "Happy Birthday", "tag": "the cousin chronicles", "person": "with {n}",
                "letter": "Dear {n},\n\nSummer plans, late nights and inside jokes nobody else gets. Here is the evidence.\n\nHappy birthday!",
                "close": "Until the next holiday", "caps": ["holiday mode", "the gang", "inside joke", "no elders allowed", "best summer", "again soon"]},
}


def chunk_solo(photos, density):
    pattern, i, k, out = DENSITY[density], 0, 0, []
    while i < len(photos):
        n = pattern[k % len(pattern)]
        left = len(photos) - i
        if left - n == 1 and n < 6:
            n += 1
        out.append(photos[i:i + n]); i += n; k += 1
    return out


def layout_for(photos, k):
    n = len(photos)
    if n == 1:
        return ["hero", "polaroid-hero", "player"][k % 3]
    if n == 2:
        return "duo"
    if n == 3:
        return "polaroid3" if k % 2 == 0 else "filmstrip"
    if n == 4:
        return "grid4" if k % 2 == 0 else "scatter"
    if n <= 6:
        return "scatter"
    return "collage"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("photos")
    ap.add_argument("-o", "--out", default="book.json")
    ap.add_argument("--name", required=True, help="who the book is for")
    ap.add_argument("--theme", default="retro", choices=sorted(THEMES))
    ap.add_argument("--relationship", default="friendship", choices=sorted(TEXT))
    ap.add_argument("--density", default="balanced", choices=sorted(DENSITY))
    ap.add_argument("--birthday", help="YYYY-MM-DD (year of the celebration); adds a calendar page")
    ap.add_argument("--from-name", default="")
    ap.add_argument("--size", default="A5", choices=["A5", "A4"])
    ap.add_argument("--bleed", type=float, default=0, help="mm, ask the print shop (usually 3)")
    ap.add_argument("--booklet", action="store_true", help="pad page count to a multiple of 4")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()

    data = json.loads(Path(a.photos).read_text())
    use = [p for p in data["photos"] if not p["duplicate_of"]]
    if not use:
        raise SystemExit("No usable photos found.")
    t = TEXT[a.relationship]
    rng = random.Random(a.seed)
    by = lambda role: sorted([p for p in use if p["role"] == role], key=lambda p: (p["taken"], p["file"]))
    cover, solo, group, persons = by("cover"), by("solo"), by("group"), by("person")

    pool = cover or solo or persons or group
    cover_ph = max(pool, key=lambda p: (p["orientation"] != "landscape" or THEMES[a.theme]["cover"] == "cover-newspaper",
                                        p["faces"] > 0, p["sharpness"]))
    spare_cover = [p for p in cover if p is not cover_ph]
    solo = [p for p in solo if p is not cover_ph] + spare_cover
    group = [p for p in group if p is not cover_ph]
    persons = [p for p in persons if p is not cover_ph]

    ids = lambda ps: [p["id"] for p in ps]
    caps = t["caps"][:]
    rng.shuffle(caps)
    cap = lambda i: caps[i % len(caps)]

    front = [{"layout": THEMES[a.theme]["cover"], "photos": [cover_ph["id"]],
              "title": t["cover"], "name": a.name, "subtitle": t["tag"]},
             {"layout": "letter", "photos": [], "title": f"For {a.name}",
              "text": t["letter"].format(n=a.name), "sign": a.from_name}]
    if a.birthday:
        d = dt.date.fromisoformat(a.birthday)
        extra = [solo.pop()] if len(solo) > 2 else []
        front.append({"layout": "calendar", "photos": ids(extra), "year": d.year, "month": d.month, "day": d.day,
                      "title": "The big day"})

    solo_pages = []
    for k, c in enumerate(chunk_solo(solo, a.density)):
        pg = {"layout": layout_for(c, k), "photos": ids(c), "title": "", "captions": [cap(k + j) for j in range(len(c))]}
        if pg["layout"] == "hero":
            pg["title"] = cap(k)
        if pg["layout"] == "player":
            pg["title"], pg["subtitle"] = "Now playing", cap(k)
        solo_pages.append(pg)

    person_pages = []
    names = sorted({p["person"] for p in persons})
    for nm in names:
        mine = [p for p in persons if p["person"] == nm]
        mx = PERSON_MAX[a.density]
        pages = math.ceil(len(mine) / mx)
        size = math.ceil(len(mine) / pages)
        for j in range(pages):
            c = mine[j * size:(j + 1) * size]
            person_pages.append({"layout": "friend", "photos": ids(c), "title": nm,
                                 "subtitle": t["person"].format(p=nm, n=a.name), "captions": [cap(j + i) for i in range(len(c))]})

    group_pages = []
    if group:
        per = 14 if a.density != "packed" else 22
        if len(group) >= 4:
            spreads = math.ceil(len(group) / (per * 2))
            sheets = spreads * 2
        else:
            sheets = len(group)
        size = math.ceil(len(group) / sheets)
        for j in range(sheets):
            c = group[j * size:(j + 1) * size]
            if c:
                group_pages.append({"layout": "group", "photos": ids(c),
                                    "title": ["The whole", "gang"][j % 2] if sheets > 1 else "The whole gang"})

    back = [{"layout": "closing", "photos": [], "title": t["close"], "subtitle": f"Happy birthday, {a.name}"}]

    # group collage goes in the middle; solo pages lead, people pages follow
    body = solo_pages + person_pages
    total = len(front) + len(body) + len(group_pages) + len(back)
    pad = 0
    if a.booklet and total % 4 == 1:
        # one page over: merging two light pages looks better than padding three
        light = sorted((q for q in solo_pages if 1 <= len(q["photos"]) <= 3), key=lambda q: len(q["photos"]))
        if len(light) >= 2:
            x, y = light[0], light[1]
            y["photos"] += x["photos"]
            y["captions"] += x["captions"]
            y["layout"], y["title"] = layout_for(y["photos"], 0), ""
            solo_pages.remove(x)
            body = solo_pages + person_pages
            total -= 1
    if a.booklet and total % 4:
        need = 4 - total % 4
        total += need
        # first make room by spreading photos over more pages; add text pages only if that is not enough
        while need:
            big = max((q for q in solo_pages if len(q["photos"]) > 1), key=lambda q: len(q["photos"]), default=None)
            if not big:
                break
            half = len(big["photos"]) // 2
            twin = dict(big, photos=big["photos"][half:], captions=big["captions"][half:])
            big["photos"], big["captions"] = big["photos"][:half], big["captions"][:half]
            for q in (big, twin):
                q["layout"] = layout_for(q["photos"], need)
                q["title"] = q["captions"][0] if q["layout"] == "hero" else ""
                if q["layout"] == "player":
                    q["title"], q["subtitle"] = "Now playing", q["captions"][0]
            solo_pages.insert(solo_pages.index(big) + 1, twin)
            body = solo_pages + person_pages
            need -= 1
        pad = need
        for i in range(pad):
            body.insert((i + 1) * len(body) // (pad + 1), {"layout": "quote", "photos": [], "title": cap(i + 2),
                                                           "text": "Write a memory, a joke or a message here."})
    if group_pages:
        mid = max(0, min(len(body), total // 2 - len(front)))
        # a two-page spread should start on an even (left-hand) page
        if len(group_pages) >= 2 and (len(front) + mid + 1) % 2:
            mid = mid - 1 if mid > 0 else mid + 1
        mid = max(0, min(len(body), mid))
        body[mid:mid] = group_pages
    pages = front + body + back
    for i, pg in enumerate(pages, 1):
        pg["page"] = i

    book = {"name": a.name, "theme": a.theme, "relationship": a.relationship, "size": a.size,
            "bleed_mm": a.bleed, "density": a.density, "photos_file": str(Path(a.photos).resolve()), "pages": pages}
    Path(a.out).write_text(json.dumps(book, indent=1, ensure_ascii=False))
    placed = {i for p in pages for i in p["photos"]}
    print(f"{len(pages)} pages | {a.theme} | {a.relationship} | {a.density} | {len(placed)}/{len(use)} usable photos placed"
          + (f" | {pad} text pages added for booklet printing" if pad else ""))
    for p in pages:
        print(f"  {p['page']:>3}  {p['layout']:<16} {len(p['photos']):>2} photos  {p.get('title','')}")
    missing = {p["id"] for p in use} - placed
    if missing:
        print("NOT placed:", ", ".join(sorted(missing)))


if __name__ == "__main__":
    main()
