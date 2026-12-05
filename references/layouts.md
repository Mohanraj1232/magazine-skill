# Layouts

Every page in `book.json`:
```json
{"page": 4, "layout": "polaroid3", "photos": ["p012","p018","p025"],
 "captions": ["first day", "canteen", "farewell"], "title": "",
 "adjust": {"p012": {"focal": [0.5, 0.3], "zoom": 1.2, "bw": true, "fit": "cover"}}}
```
`focal` is the point kept in view (0,0 top-left; 1,1 bottom-right). `zoom` above 1 crops tighter. `fit: "contain"` shows the whole photo. A page may set its own `"theme"` to change colours of decorations; fonts and background follow the book theme.

| Layout | Photos | Fields used | Good for |
|---|---|---|---|
| cover-newspaper | 1 | title, name, subtitle | retro, newspaper covers; landscape or square photo |
| cover-polaroid | 1 | title, name, subtitle | soft scrapbook covers; portrait photo |
| letter | 0 | title, text, sign | personal message, about 90 words or fewer |
| calendar | 0-1 | year, month, day, title | birth date circled |
| hero | 1 | title | the best single shot |
| polaroid-hero | 1 | captions | one sweet moment |
| player | 1 | title, subtitle | music-player page; use a song title only, no lyrics |
| duo | 2 | captions | before and after, two moods |
| polaroid3 | 3 | captions | three per side, six per sheet |
| filmstrip | 2-4 | captions | sequences; landscape photos work best |
| grid4 | 4 | title | tidy set of four |
| scatter | 3-6 | captions | casual pile of polaroids |
| collage | 2-30 | title | many small moments |
| friend | 1-12 | title, subtitle, captions (1-2 photos) | one page per person |
| group | 1-40 | title | middle spread; two consecutive pages |
| quote | 0 | title, text | a message page |
| closing | 0 | title, subtitle | last page |

Captions look best under about 25 characters. Text in Tamil script and English both render; other scripts depend on fonts installed on the machine, so check the preview.
