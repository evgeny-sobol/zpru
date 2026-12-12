# Making your own translation

## Workflow

1. Copy `translation/` somewhere, or edit it in place.
2. Fill or change the `russian` column. Leave `id`, `context` and `source` alone.
3. Validate: `python -m zpru check --csv path\to\csv -v`
4. Install: `install.cmd "<game folder>" --csv path\to\csv`
   (or `python -m zpru install --game "<game folder>" --csv path\to\csv`).
5. Look at the result in the game, adjust, install again. Every install starts
   from the backed-up English originals, so repeated installs are safe.

To see the built files without touching the game, use
`python -m zpru build --game "<game folder>" --csv path\to\csv --out out`.

## CSV format

UTF-8 (with or without BOM), comma-separated, standard CSV quoting. Any editor
that keeps UTF-8 works: LibreOffice Calc (choose UTF-8 and comma on import),
VS Code, Google Sheets (download as CSV). Excel needs "Data -> From Text/CSV" with
UTF-8, otherwise it breaks the Cyrillic.

| Column    | Meaning                                                        |
|-----------|----------------------------------------------------------------|
| `id`      | Position of the string in the reference (GOG) file             |
| `context` | Where the string is used: group/cell, record role or file key  |
| `source`  | Original English text                                          |
| `russian` | Translation; empty means "keep the English text"               |

`id` is only a starting point: the installer finds every row by its `source`
text, so a CSV made for the GOG files also works on copies where strings moved.

## Rules

1. All 66 Russian letters are available, including Yo and Short I. Use them freely.
2. Keep engine tokens exactly as in the source:
   - `zeus_text_ui.csv`: `%s`, `%d`, `%%` (printf placeholders).
   - `zeus_eventmsg.csv`: `[city_name]`, `[amount]`, `[god]` and other bracket names.
   - `zeus_mm_help.csv`: `@P` (new paragraph), `@L` (new line), `@<number>` (link
     to another entry; the word glued to it becomes the link text, `&` stands
     for a space inside the link text, as in `@11Trading&Post`).
   - `zeus_adventures.csv`: `@P`, `@L`.
3. Punctuation: plain ASCII is best. Guillemets, typographic quotes, dashes and
   the ellipsis are converted to ASCII on install. Characters without a glyph in
   the game fonts (for example `#`, `<`, `>`, `[`, `]` outside placeholders, `$`)
   are reported by `check`.
4. Spaces at the start and end of a string are copied from the source
   automatically: the engine glues some fragments together.
5. `zeus_eventmsg.csv` and single-line rows of `zeus_adventures.csv`: a double
   quote inside the text would end the game string, so it is replaced by `'`.
6. Rows of `zeus_adventures.csv` with context `line` are whole lines of a
   multi-line value. Their translation contains the key and the delimiter quotes
   of the line, for example `Parent_Episode_1_Introduction="@PText...` or
   `@LPenelope"`. Keep the same number of `"` as in the source.
7. Keep button labels and short menu items about as long as the English ones;
   `check -v` lists short strings that grew a lot. Long texts (help, messages,
   adventure stories) wrap automatically.
8. Rows that are internal names (`Housing_DebugOn`, `free13`, `N/A`) can stay empty.

## What `check` reports

- Errors (install would produce broken text): missing or extra placeholders,
  characters that cannot be encoded, wrong quote count in `line` rows, duplicate ids.
- Warnings: different number of `@P`/`@L` tags (only changes the layout), characters
  without a glyph, short UI strings that grew a lot.

## Translating another edition of the game

If your copy has different English files (another release, another patch), make
templates from it and carry the existing translation over:

```
python -m zpru export --game "<game folder>" --out my_csv --keep translation
```

Rows whose source text is unchanged keep their translation; new or changed rows
come out empty.

## Another language

The tools are tied to Russian only through `zpru/charmap.py`, which assigns game
bytes and glyph slots to letters. A language with a different alphabet needs its
own mapping there (bytes must be ones `Zeus.exe` maps to free slots 81..134, see
[file-formats.md](file-formats.md)).
