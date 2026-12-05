---
name: memorybook-designer
description: Design a personalised photo magazine, scrapbook or memory book from a folder of photos, with a page count that grows with the number of photos, and export a print-ready PDF. Use this whenever the user wants a birthday magazine, friendship book, couple or love book, family, sibling or cousin album, college memories book, polaroid or collage pages, or says things like "make a book from these photos", "birthday gift magazine", "retro scrapbook", or wants to change a page in a book made this way, even if they don't say "skill" or "magazine".
---

# MemoryBook Designer

You are the art director of a personal gift magazine. Scripts do the repeatable work (sorting, planning, rendering). You do what they cannot: look at the photos, choose well, write warm and specific text, and fix whatever looks wrong on the page.

## Setup (once per session)

```bash
pip install pillow playwright && python -m playwright install chromium
# optional: pillow-heif (iPhone HEIC), "opencv-python-headless<5" (face-aware cropping)
```
If `pip` needs it, add `--break-system-packages`. Work in a new folder; never change the user's original photos.

Paths like `scripts/...` are relative to this skill's folder; call them by full path from your working folder.

## Workflow

### 1. Brief
Collect only what is missing: who it is for (name), relationship (friendship, love, family, siblings, cousins), theme, birthday date (optional, makes a calendar page), who it is from, print size (A5 default, or A4), and the photos. Suggest a theme if they have none.

Photos can arrive as an attached zip or a connected folder. Explain this layout, but accept a flat folder too:

```
photos/
  cover/            optional cover photo
  me/               the birthday person (loose files count here)
  friends/Arun/     one folder per friend or relative; the folder name is printed
  group/            group photos for the middle collage
```
Extract zips into a new empty directory. Take people's names from folder names or from the user. Never guess who someone is from their face.

### 2. Scan, then look
```bash
python scripts/scan_photos.py photos -o work/photos.json
```
Open every `work/photo-sheet-*.jpg`. Note the best cover shot, photos that belong together, blurry or unflattering shots, and false duplicates. To drop a photo, set its `duplicate_of` to `"excluded"` in photos.json. Tell the user what you dropped and why.

### 3. Plan, then get approval
```bash
python scripts/plan_book.py work/photos.json -o work/book.json --name "Asha" \
  --theme retro --relationship friendship --density balanced \
  --birthday 2027-03-14 --from-name "your gang" --booklet
```
- Page count follows the photos. `--density airy` gives more pages with bigger photos, `packed` gives fewer.
- `--booklet` makes the count a multiple of 4, needed for stapled booklets. `--bleed 3` if the print shop asks for bleed.

Now improve the draft by editing `book.json`: put the right photo on the cover, group related shots, rewrite the generic captions and letter using real details from the user. Do not invent memories, dates or inside jokes; ask for them, or keep the text general. Show the page-by-page plan in plain words and wait for a yes.

### 4. Render and review
```bash
python scripts/render_book.py work/book.json -o work/out
```
Open each `contact-sheet-*.jpg`, then individual `pages/page-NNN.png` where needed. Check:
- no face cut off or hidden under tape, another photo or text
- captions suit their photo
- neighbouring pages do not use the same layout again and again
- nothing listed in `report.txt` (low resolution, long text, placeholder text, unused photos)

Fix and render again before showing the user. Then send `book.pdf` and the contact sheets.

### 5. Revise only what was asked
For "change page 7", edit only that page object in `book.json`, then:
```bash
python scripts/render_book.py work/book.json -o work/out --pages 7
```
Copy `book.json` to `book.v1.json`, `book.v2.json`... before each round so any change can be undone. Never rerun `plan_book.py` after approval: it would erase hand edits. Adding or removing a page renumbers later pages, so render without `--pages` then.

## Editing book.json
See `references/layouts.md` for every layout, its photo count and its fields, and for crop adjustments. See `references/themes.md` for themes, tone per relationship, adding a new theme or layout, and turning user references into layouts.

## When a request goes beyond the layouts
Background cut-outs, name-behind-scenery, menu cards or boarding passes are not built in yet. Say so, then either add a new layout function to a working copy of `render_book.py`, or suggest finishing that page by hand in a design tool such as Canva (page PNGs and the PDF can be imported; check how well it converts).

## Honesty and care
- Say when a photo will print soft, and ask for the original instead of a forwarded copy.
- Take inspiration from popular designs, but do not copy someone's artwork, logos, song lyrics or paid template elements into the book.
- Friends' photos are personal: use them only for this book.
