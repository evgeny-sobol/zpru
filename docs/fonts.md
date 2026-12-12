# Using another font

The game draws text from 18 bitmap fonts stored in `DATA/Zeus_Fonts.sg3` (index)
and `DATA/Zeus_Fonts.555` (pixels). The installer re-renders 128 glyphs in each
of them from a TrueType/OpenType font: 52 Latin letters, 10 digits, 18 punctuation
marks and 48 Cyrillic letters. Everything else in the font files stays original.

## Quick start

```
python -m zpru preview-font --game "<game folder>" --font C:\path\MyFont.ttf --out preview.png
python -m zpru install      --game "<game folder>" --font C:\path\MyFont.ttf
```

The preview draws sample lines in several game fonts on backgrounds similar to
the game panels, at 2x zoom, positioned the way the engine positions glyphs. Use
`--text "..."` to preview your own line.

## Choosing a font

- It must contain all Latin letters, digits, the punctuation `! " % * ( ) - + = : ; ' ? \ / , . _`
  and the Cyrillic alphabet.
- Glyphs end up 7 to 24 pixels tall (most UI text uses a cap height of 9 px), so
  fonts with open shapes, a large x-height and simple strokes read best.
  Condensed or monospaced sans fonts keep labels short enough for the buttons.
- The license must allow redistribution if you plan to share the result. Victor
  Mono, the default, uses the SIL Open Font License.

## What can be tuned in `zpru/fonts.py`

| Name             | Effect                                                             |
|------------------|--------------------------------------------------------------------|
| `STYLES`         | Glyph colours per font role: gradient top/bottom and shadow colour |
| `font_profile()` | Which game font gets which style                                   |
| `render_glyph()` | Cap height per font size, threshold `thr` (stroke weight), spacing |
| `PREVIEW_LINES`  | Sample text and backgrounds of the preview                         |

Font roles in the original game:

| Fonts                  | Used for                              | Style          |
|------------------------|---------------------------------------|----------------|
| 0, 9                   | Black text on parchment (1-bit fonts) | `mono_black`   |
| 1, 2, 7, 8, 11, 14, 17 | Dark text on blue marble panels       | `dark_navy`    |
| 3, 10, 13, 15          | Highlighted and hovered items         | `bright_gold`  |
| 4                      | Green text                            | `bright_green` |
| 5, 6                   | Large titles                          | `title_bright` |
| 12, 16                 | Light text on dark panels             | `bright_white` |

## Constraints set by Zeus.exe

These are facts about the engine; the builder already respects them.

- Base glyph height per font: 9 (font 0), 23 (font 5), 24 (font 6), 7 (font 17),
  11 for all others. A glyph for a byte >= 0x80 is lifted by
  `glyph height - base height`, so Cyrillic glyphs are made exactly as tall as
  the base height and letters with accents (Yo, Short I) 2 to 4 px taller.
- Bytes 0xB9, 0xA5, 0xEA, 0xCA, 0xE6, 0xC6, 0xF1, 0xD1, 0xB3, 0xA3, 0xF3, 0xD3,
  0x9F, 0x8F, 0xBF, 0xAF, 0x9C, 0x8C are always lifted by exactly 2 px.
- Glyphs are placed side by side without extra spacing; the gap between letters
  is part of each glyph (1 px, 2 px for the large fonts).
- The space has no glyph; its width is fixed by the engine.
- Opaque pixel runs are at most 127 pixels and the colour 0xF81F is reserved as
  transparent.

See [file-formats.md](file-formats.md) for the container layout.
