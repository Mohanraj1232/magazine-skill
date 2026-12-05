# Themes, relationships and growth

## Themes (assets/themes.json)
| Theme | Mood | Cover |
|---|---|---|
| retro | warm paper, brick red, mustard | newspaper |
| vintage-newspaper | off-white, ink, typewriter | newspaper |
| maroon-scrapbook | deep maroon, cream, hearts | polaroid |
| cherry-blossom | soft pink, petals | polaroid |
| minimal | white space, black type | polaroid |
| polaroid-pop | sunny yellow, grid paper | polaroid |

New theme: copy an entry and change colours (`bg, paper, ink, accent, accent2, dark`), fonts (`head, script, body` from Abril, Playfair, Caveat, Elite, Lora, Poppins), `texture` (grain, petals, grid, none) and `deco` (one symbol). Add it to a working copy, render a short test book, and check contrast.

## Relationship tone
| Relationship | Tone | Page ideas |
|---|---|---|
| friendship | teasing, energetic | a page per friend, group spread |
| love | warm, quiet, specific | letter, calendar of a special date, fewer photos per page |
| family | grateful, nostalgic | old and new photos side by side |
| siblings | playful rivalry | childhood against now with duo |
| cousins | holiday chaos | group collage, filmstrips |

Write in the user's own mix of languages if they use one.

## Turning a reference design into a layout
When the user shares a screenshot or link they like, note: what makes it work, number of photos, photo shapes, where text sits, theme and relationship it suits. Rebuild the idea as an `L_name(c, pg, W, H)` function in `render_book.py` (coordinates in mm on an A5 grid) and register it in `LAYOUTS` with its minimum and maximum photos. Draw your own decorations; do not lift theirs.

## Learning from feedback
When the user corrects something that should apply to every book, propose adding it to this file as a rule, so the skill improves.
