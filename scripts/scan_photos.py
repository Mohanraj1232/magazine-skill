#!/usr/bin/env python3
"""Scan a photo folder and write photos.json (size, role, sharpness, duplicates, focal point).

Folder convention (all optional; loose photos are treated as the main person's photos):
  cover/            photo(s) for the cover
  me/               the birthday person / main subject
  friends/<Name>/   one sub-folder per friend or family member
  group/            group photos for the middle spread
"""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageOps, ImageFilter, ImageStat, ImageDraw

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF = True
except ImportError:
    HEIF = False

try:
    import cv2, numpy as np
    _xml = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    FACE = cv2.CascadeClassifier(str(_xml)) if _xml.exists() else None
    if FACE is not None and FACE.empty():
        FACE = None
except Exception:
    FACE = None

EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}


def dhash(im):
    g = im.convert("L").resize((9, 8), Image.LANCZOS)
    px = list(g.tobytes())
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = (bits << 1) | (px[y * 9 + x] > px[y * 9 + x + 1])
    return bits


def sharpness(im):
    g = im.convert("L")
    g.thumbnail((800, 800))
    return round(ImageStat.Stat(g.filter(ImageFilter.FIND_EDGES)).var[0], 1)


def focal_point(im):
    """Return (fx, fy) in 0..1 around detected faces. Face *position* only, no identification."""
    default = (0.5, 0.35 if im.height > im.width else 0.45)
    if FACE is None:
        return default, 0
    small = im.convert("L")
    small.thumbnail((900, 900))
    faces = FACE.detectMultiScale(np.array(small), 1.1, 6, minSize=(30, 30))
    if len(faces) == 0:
        return default, 0
    x0 = min(f[0] for f in faces); y0 = min(f[1] for f in faces)
    x1 = max(f[0] + f[2] for f in faces); y1 = max(f[1] + f[3] for f in faces)
    return (round(float(x0 + x1) / 2 / small.width, 3), round(float(y0 + y1) / 2 / small.height, 3)), len(faces)


def role_for(rel):
    parts = rel.parts[:-1]
    low = [p.lower() for p in parts]
    if low and low[0] == "cover":
        return "cover", None
    if low and low[0] in ("group", "groups", "college"):
        return "group", None
    if low and low[0] in ("friends", "family", "people") and len(parts) > 1:
        return "person", parts[1]
    return "solo", None


def thumb_sheets(photos, outdir, per=48, cols=8, cell=200):
    """Numbered thumbnails so the designer can actually look at every photo."""
    for old in outdir.glob("photo-sheet-*.jpg"):
        old.unlink()
    for s in range(0, len(photos), per):
        part = photos[s:s + per]
        sheet = Image.new("RGB", (cols * cell, ((len(part) + cols - 1) // cols) * (cell + 18)), "#222")
        d = ImageDraw.Draw(sheet)
        for i, ph in enumerate(part):
            x, y = (i % cols) * cell, (i // cols) * (cell + 18)
            with Image.open(ph["path"]) as raw:
                t = ImageOps.exif_transpose(raw).convert("RGB")
            t.thumbnail((cell - 8, cell - 8))
            sheet.paste(t, (x + (cell - t.width) // 2, y + (cell - t.height) // 2))
            d.text((x + 6, y + cell + 3), f"{ph['id']} {ph['person'] or ph['role']}", fill="white")
        sheet.save(outdir / f"photo-sheet-{s // per + 1}.jpg", quality=85)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("-o", "--out", default="photos.json")
    a = ap.parse_args()
    root = Path(a.folder).resolve()
    if not root.is_dir():
        sys.exit(f"Not a folder: {root}")
    photos, skipped = [], []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS or any(s.startswith((".", "__MACOSX")) for s in p.relative_to(root).parts):
            continue
        rel = p.relative_to(root)
        try:
            with Image.open(p) as raw:
                taken = str(raw.getexif().get(306, ""))
                im = ImageOps.exif_transpose(raw).convert("RGB")
        except Exception as e:
            why = "HEIC support missing (pip install pillow-heif)" if p.suffix.lower() in (".heic", ".heif") and not HEIF else str(e)
            skipped.append({"file": str(rel), "reason": why})
            continue
        role, person = role_for(rel)
        focal, faces = focal_point(im)
        r = im.width / im.height
        photos.append({
            "id": f"p{len(photos)+1:03d}", "file": str(rel), "path": str(p),
            "width": im.width, "height": im.height,
            "orientation": "landscape" if r > 1.15 else "portrait" if r < 0.87 else "square",
            "role": role, "person": person, "taken": taken,
            "sharpness": sharpness(im), "focal": list(focal), "faces": faces,
            "hash": f"{dhash(im):016x}", "duplicate_of": None, "warnings": [],
        })
    # near-duplicates: keep the biggest / sharpest copy
    ranked = sorted(photos, key=lambda x: (x["width"] * x["height"], x["sharpness"]), reverse=True)
    kept = []
    for ph in ranked:
        h = int(ph["hash"], 16)
        twin = next((k for k in kept if k["role"] == ph["role"] and k["person"] == ph["person"]
                     and bin(h ^ int(k["hash"], 16)).count("1") <= 4), None)
        if twin:
            ph["duplicate_of"] = twin["id"]
        else:
            kept.append(ph)
    for ph in photos:
        if max(ph["width"], ph["height"]) < 1400:
            ph["warnings"].append("small file: keep it in a small slot, or get the original")
        if ph["sharpness"] < 60:
            ph["warnings"].append("may be blurry: check by eye")
    data = {"root": str(root), "photos": photos, "skipped": skipped}
    Path(a.out).write_text(json.dumps(data, indent=1, ensure_ascii=False))
    usable = [p for p in photos if not p["duplicate_of"]]
    thumb_sheets(usable, Path(a.out).resolve().parent)
    people = {}
    for p in usable:
        if p["role"] == "person":
            people[p["person"]] = people.get(p["person"], 0) + 1
    print(f"{len(photos)} photos, {len(usable)} usable, {len(photos)-len(usable)} near-duplicates, {len(skipped)} unreadable")
    print("solo:", sum(p["role"] == "solo" for p in usable), "| group:", sum(p["role"] == "group" for p in usable),
          "| cover:", sum(p["role"] == "cover" for p in usable), "| people:", people or "none")
    warn = [p for p in usable if p["warnings"]]
    if warn:
        print(f"{len(warn)} photos have warnings (see photos.json), e.g.:")
        for p in warn[:8]:
            print("  ", p["id"], p["file"], "-", "; ".join(p["warnings"]))
    for s in skipped:
        print("  skipped:", s["file"], "-", s["reason"])


if __name__ == "__main__":
    main()
