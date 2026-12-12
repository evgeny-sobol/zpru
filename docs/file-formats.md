# File formats and engine facts

Everything here was established on the GOG edition (`Zeus.exe` MD5
`7423a12681188325cab04f72b7dc64f1`) by reading the files and the executable;
nothing in `Zeus.exe` is modified by this project.

## Zeus_Text.eng (UI strings)

| Offset         | Content                                                          |
|----------------|------------------------------------------------------------------|
| `0x00..0x0D`   | Signature `Zeus textfile.`                                       |
| `0x10..0x1F`   | Four u32 header values, kept as is                               |
| `0x20..0x27`   | Two u32 lead values                                              |
| `0x28..`       | 998 pairs `(u32 count, u32 pointer)`, one per string group       |
| `..0x1F5B`     | Remaining bytes of the list area, kept as is                     |
| `0x1F5C..`     | String pool: NUL-terminated strings                              |

- A group pointer is relative to `0x1F5C` and points at the first byte of a string;
  string k of the group is reached by stepping over k NULs. Groups may overlap.
- Strings can grow or shrink: the builder rewrites the pool and recomputes every
  pointer. The GOG file has 8256 strings, 8225 of them are exported to the CSV.
- The 1920x1080 resolution patcher removes 7 empty strings and edits one, and
  leaves the pointers of groups 7, 72 and 246 one byte off. The builder moves such
  pointers to the start of the next string, which is the intended one.

## Zeus_MM.eng (encyclopedia, help, messages)

| Offset           | Content                                                        |
|------------------|----------------------------------------------------------------|
| `0x00..0x0C`     | Signature `Zeus MM file.`                                      |
| `0x18..0x13897`  | 1000 records of 80 bytes                                       |
| `+68..+79`       | Three u32 pointers per record: title, subtitle, body           |
| `0x13898..`      | String pool: NUL-terminated strings                            |

Text tags: `@P` paragraph, `@L` line break, `@<number>` link to entry `<number>`
with the glued word as link text (`&` = space inside the link text).

## Model/Zeus eventmsg.txt and Adventures/<name>/<name>.txt

cp1252 text. Values are in double quotes: `KEY "text"` in eventmsg,
`Key="text"` in adventures. Adventure values may span lines (`@P`/`@L` tags at the
start of continuation lines). Lines starting with `;` are comments.

## How CSV rows are matched to your files

Each row's `id` gives the expected position (string index or line number) in the
GOG files. The installer looks there first; if the text differs, it searches
nearby (64 positions both ways) and follows the shift it finds, then falls back to
a unique match anywhere in the file. A string that differs from the source only in
numbers (like a resolution label) gets the translation with the game's numbers.
Rows that cannot be found are reported and left in English. If fewer than half of
the translated rows of a file are found, the file is assumed not to be an English
original and nothing is installed.

## Glyph table in Zeus.exe

A 256-byte table at file offset `0x23BE0C` (VA `0x0063BE0C`) maps every text byte
to a 1-based glyph slot of the current font (0 = no glyph):

| Slots     | Characters                                                   |
|-----------|--------------------------------------------------------------|
| 1..26     | `a`..`z`                                                     |
| 27..52    | `A`..`Z`                                                     |
| 53..62    | `1`..`9`, `0`                                                |
| 63..80    | `! " % * ( ) - + = : ; ' ? \ / , . _`                        |
| 81..134   | Accented Latin letters, reached through bytes `0x80..0xFF`   |

The translation puts 48 unique Cyrillic letters into 48 of the 50 distinct
extended slots, choosing for each letter a byte the table already maps to that
slot (`zpru/charmap.py`). The other 18 Russian letters are encoded as the Latin
letters of the same shape. The installer locates the table by its Latin layout
and verifies all 48 bytes before writing anything.

## Zeus_Fonts.sg3 + Zeus_Fonts.555

- `.sg3` version `0xD5`: 680-byte header, 200 bitmap records of 200 bytes, then
  64-byte image records from offset 40680. Image record: u32 offset, u32 length,
  u32 uncompressed length at `+0`, s16 width and height at `+20`, u16 type at `+50`.
  Header: u32 record count (2612) at `+16`, u32 total size at `+28`, u32 `.555`
  payload size at `+32`.
- Records 1..200 are `Zeus_system.bmp`; records 201..2612 are 18 fonts x 134 glyphs.
- `Zeus.exe` reads `Zeus_Fonts.555` sequentially and ignores the stored offsets:
  after the 4-byte header and 39214 bytes of system images it advances by each
  record's length. The `.555` must therefore be written in record order, with
  lengths in the `.sg3` matching exactly.
- Glyph pixels are row-aligned RLE: `0xFF n` skips n transparent pixels, `n`
  (1..127, read as a signed byte) is followed by n little-endian RGB555 pixels
  with bit 15 set. Type `0x0100` (or `0x0114` for the 1-bit fonts 0 and 9).
- For bytes >= 0x80 the engine lifts a glyph by `max(0, height - base height)`,
  except 18 Polish/cedilla bytes (lifted by 2) and `0xC7`, `0xE7` (not lifted).
  Base heights: 9 (font 0), 23 (font 5), 24 (font 6), 7 (font 17), 11 otherwise.
