"""Russian text -> Zeus single-byte encoding.

Zeus.exe draws text glyph by glyph: every byte 0x20..0xFF is looked up in a
256-byte table inside Zeus.exe that returns a 1-based glyph slot (1..134) of the
current font. The game has no code page, so Cyrillic is placed into slots that
already exist:

- 18 Cyrillic letters that look exactly like Latin ones reuse the Latin bytes
  (homoglyphs), so they need no glyph of their own.
- 48 unique Cyrillic letters take 48 of the 50 extended slots 81..134. Each one
  is reached through a byte 0x80..0xFF that Zeus.exe maps to that slot.

Latin letters, digits and ASCII punctuation keep their bytes and slots, so any
text left in English stays readable. Zeus.exe itself is never modified.
"""
from __future__ import annotations

# Unique Cyrillic letter -> (1-based glyph slot 81..134, byte 0x80..0xFF).
# Verified against the glyph table of the GOG Zeus.exe (see zpru.exe).
# Yo and Short I use bytes outside the hardcoded Polish/cedilla list of
# Zeus.exe, so the engine applies the generic vertical shift to them.
UNIQUE_CYR = {
    # 22 unique capitals
    '\u0411': (112, 0xC1),  # Be
    '\u0413': (113, 0xC2),  # Ghe
    '\u0414': (114, 0xC0),  # De
    '\u0401': (115, 0xCB),  # Io (Yo)
    '\u0416': (116, 0xC8),  # Zhe
    '\u0417': (117, 0xCD),  # Ze
    '\u0418': (118, 0xCE),  # I
    '\u0419': (119, 0xCC),  # Short I
    '\u041B': (120, 0xD3),  # El
    '\u041F': (121, 0xD4),  # Pe
    '\u0423': (122, 0xD2),  # U
    '\u0424': (123, 0xD6),  # Ef
    '\u0426': (124, 0xDA),  # Tse
    '\u0427': (125, 0xDB),  # Che
    '\u0428': (126, 0xD9),  # Sha
    '\u0429': (127, 0xA1),  # Shcha
    '\u042A': (130, 0xB0),  # Hard sign
    '\u042B': (131, 0xC5),  # Yeru
    '\u042C': (132, 0xD8),  # Soft sign
    '\u042D': (133, 0xE5),  # E
    '\u042E': (134, 0xF8),  # Yu
    '\u042F': (105, 0xC4),  # Ya
    # 26 unique small letters
    '\u0431': (81, 0xB9),   # be
    '\u0432': (82, 0xE1),   # ve
    '\u0433': (83, 0x85),   # ghe
    '\u0434': (84, 0xE2),   # de
    '\u0451': (85, 0xEB),   # io (yo)
    '\u0436': (86, 0xE9),   # zhe
    '\u0437': (87, 0xE8),   # ze
    '\u0438': (88, 0x98),   # i
    '\u0439': (89, 0xEF),   # short i
    '\u043A': (90, 0xED),   # ka
    '\u043B': (91, 0xEC),   # el
    '\u043C': (92, 0xEE),   # em
    '\u043D': (93, 0xF6),   # en
    '\u043F': (94, 0xF3),   # pe
    '\u0442': (95, 0xF2),   # te
    '\u0444': (96, 0xF4),   # ef
    '\u0446': (97, 0xFC),   # tse
    '\u0447': (98, 0xFA),   # che
    '\u0448': (99, 0xF9),   # sha
    '\u0449': (100, 0xFB),  # shcha
    '\u044A': (101, 0x80),  # hard sign
    '\u044B': (102, 0xE4),  # yeru
    '\u044C': (103, 0x87),  # soft sign
    '\u044D': (104, 0xDF),  # e
    '\u044E': (106, 0xC9),  # yu
    '\u044F': (107, 0xDC),  # ya
}

# Cyrillic letters drawn with the Latin glyph of the same shape.
HOMOGLYPHS = {
    '\u0410': b'A',  # A
    '\u0412': b'B',  # Ve
    '\u0415': b'E',  # Ie
    '\u041A': b'K',  # Ka
    '\u041C': b'M',  # Em
    '\u041D': b'H',  # En
    '\u041E': b'O',  # O
    '\u0420': b'P',  # Er
    '\u0421': b'C',  # Es
    '\u0422': b'T',  # Te
    '\u0425': b'X',  # Ha
    '\u0430': b'a',  # a
    '\u0435': b'e',  # ie
    '\u043E': b'o',  # o
    '\u0440': b'p',  # er
    '\u0441': b'c',  # es
    '\u0443': b'y',  # u
    '\u0445': b'x',  # ha
}

# Typographic punctuation folded to ASCII on import.
PUNCT_NORM = {
    '\u00AB': '"',    # left guillemet
    '\u00BB': '"',    # right guillemet
    '\u201C': '"',
    '\u201D': '"',
    '\u201E': '"',
    '\u2018': "'",
    '\u2019': "'",
    '\u2014': '-',    # em dash
    '\u2013': '-',    # en dash
    '\u2026': '...',
    '\u00A0': ' ',    # no-break space
    '\u2116': 'N',    # numero sign
}

# ASCII characters that have a glyph in the game fonts (slots 1..80) plus space.
DRAWABLE_ASCII = set(
    'abcdefghijklmnopqrstuvwxyz'
    'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    '0123456789'
    '!"%*()-+=:;\'?\\/,._ '
)

# Latin/ASCII glyph slots (1-based) as laid out in every game font.
ASCII_SLOTS = {}
for _i, _ch in enumerate('abcdefghijklmnopqrstuvwxyz'):
    ASCII_SLOTS[_ch] = _i + 1
for _i, _ch in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZ'):
    ASCII_SLOTS[_ch] = _i + 27
for _i, _ch in enumerate('1234567890'):
    ASCII_SLOTS[_ch] = _i + 53
ASCII_SLOTS.update({
    '!': 63, '"': 64, '%': 65, '*': 66, '(': 67, ')': 68,
    '-': 69, '+': 70, '=': 71, ':': 72, ';': 73, "'": 74,
    '?': 75, '\\': 76, '/': 77, ',': 78, '.': 79, '_': 80,
})


def is_supported(ch: str) -> bool:
    """True if `ch` can be encoded (it may still lack a glyph, see DRAWABLE_ASCII)."""
    return ch in UNIQUE_CYR or ch in HOMOGLYPHS or ch in PUNCT_NORM or ord(ch) < 128


def encode_ru(text: str) -> bytes:
    """Encode Russian/ASCII text to the game's byte encoding. Unknown characters become '?'."""
    out = bytearray()
    for ch in text:
        if ch in PUNCT_NORM:
            out.extend(PUNCT_NORM[ch].encode('ascii'))
        elif ch in UNIQUE_CYR:
            out.append(UNIQUE_CYR[ch][1])
        elif ch in HOMOGLYPHS:
            out.extend(HOMOGLYPHS[ch])
        elif ord(ch) < 128:
            out.append(ord(ch))
        else:
            out.append(ord('?'))
    return bytes(out)
