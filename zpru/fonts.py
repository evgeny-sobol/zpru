"""Rebuild DATA/Zeus_Fonts.sg3 + DATA/Zeus_Fonts.555 with Cyrillic glyphs.

Format facts this builder depends on (GOG Zeus.exe):

- Zeus_Fonts.sg3 is the index, Zeus_Fonts.555 holds the pixels. SG3 version
  0xD5: 680-byte header, 200 bitmap records of 200 bytes, then 64-byte image
  records starting at 40680. Image record k: u32 offset, u32 length, u32
  uncompressed length at +0, s16 width/height at +20, u16 type at +50.
- Records 1..200 belong to Zeus_system.bmp, records 201..2612 are 18 fonts of
  134 glyphs each. Font f, slot s (1-based) is record 201 + f * 134 + s - 1.
- Zeus.exe ignores record offsets for this file: it reads the .555 sequentially
  (header, then 39214 bytes of system images, then every glyph in record order,
  advancing by record length). The .555 is therefore rewritten in record order.
- Glyph pixels: row-aligned RLE. `0xFF n` skips n transparent pixels, `n` (n <=
  127, read as a signed byte) is followed by n RGB555 pixels with bit 15 set.
- Vertical placement: for bytes >= 0x80 the engine lifts the glyph by
  max(0, glyph height - base height of the font), except for 18 Polish/cedilla
  bytes that it lifts by exactly 2 px (and 0xC7, 0xE7, lifted by 0).

All Latin letters, digits and punctuation are re-rendered too, so English and
Russian text share one typeface. Glyph colours follow the role of each font
(dark text on marble, gold highlight, green, titles, light text on dark panels).
"""
from __future__ import annotations

import struct
from typing import Dict, List, Tuple

from . import charmap

HEADER_SIZE = 680
MAX_BITMAP_RECORDS = 200
BITMAP_RECORD_SIZE = 200
IMAGE_BASE = HEADER_SIZE + MAX_BITMAP_RECORDS * BITMAP_RECORD_SIZE  # 40680
RECORD_SIZE = 64
FIRST_FONT_RECORD = 201
FONTS = 18
SLOTS = 134
NUM_RECORDS = FIRST_FONT_RECORD - 1 + FONTS * SLOTS  # 2612
SYS_END_OFFSET = 39218  # 4-byte header + 39214 bytes of Zeus_system.bmp images

DIACRITIC_CHARS = {'Ё', 'Й', 'ё', 'й'}  # Io, Short I (both cases)
POLISH_BYTES = {
    0xB9, 0xA5, 0xEA, 0xCA, 0xE6, 0xC6, 0xF1, 0xD1, 0xB3,
    0xA3, 0xF3, 0xD3, 0x9F, 0x8F, 0xBF, 0xAF, 0x9C, 0x8C,
}

# Colour presets: (top colour, bottom colour, shadow or None)
STYLES = {
    'mono_black': ((0, 0, 0), (0, 0, 0), None),
    'dark_navy': ((12, 24, 48), (4, 12, 28), None),
    'bright_gold': ((255, 245, 130), (255, 195, 20), (16, 20, 36)),
    'bright_green': ((170, 255, 175), (60, 235, 95), (10, 28, 22)),
    'title_bright': ((235, 248, 255), (135, 210, 245), (8, 20, 40)),
    'bright_white': ((250, 252, 255), (215, 235, 248), (8, 20, 40)),
}


class FontFormatError(Exception):
    pass


def _pil():
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as e:  # pragma: no cover
        raise SystemExit('Для шрифтов нужен Pillow: pip install -r requirements.txt') from e
    return Image, ImageDraw, ImageFont


def engine_base_h(font_idx: int) -> int:
    """Base glyph height Zeus.exe assumes for each font (dword [0xF13960])."""
    return {5: 23, 6: 24, 0: 9, 17: 7}.get(font_idx, 11)


def engine_y_shift(byte_val: int, glyph_h: int, font_idx: int) -> int:
    if byte_val < 0x80:
        return 0
    if byte_val in POLISH_BYTES:
        return 2
    if byte_val in (0xC7, 0xE7):
        return 0
    return max(0, glyph_h - engine_base_h(font_idx))


def _expand555(v: int):
    r = ((v & 0x7C00) >> 7) | ((v & 0x7000) >> 12)
    g = ((v & 0x03E0) >> 2) | ((v & 0x0300) >> 7)
    b = ((v & 0x001F) << 3) | ((v & 0x001C) >> 2)
    return (r, g, b, 255)


def _compress555(r: int, g: int, b: int) -> int:
    return 0x8000 | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)


def check_format(sg3: bytes, p555: bytes) -> None:
    if len(sg3) < IMAGE_BASE + (NUM_RECORDS + 1) * RECORD_SIZE:
        raise FontFormatError('Zeus_Fonts.sg3 слишком короткий')
    if struct.unpack_from('<I', sg3, 16)[0] != NUM_RECORDS:
        raise FontFormatError('в Zeus_Fonts.sg3 не 2612 записей изображений')
    sys_len = sum(struct.unpack_from('<I', sg3, IMAGE_BASE + k * RECORD_SIZE + 4)[0] for k in range(1, 201))
    if 4 + sys_len != SYS_END_OFFSET:
        raise FontFormatError('неожиданная структура Zeus_system.bmp в Zeus_Fonts.sg3')
    total = 4 + sum(struct.unpack_from('<I', sg3, IMAGE_BASE + k * RECORD_SIZE + 4)[0]
                    for k in range(1, NUM_RECORDS + 1))
    if total != len(p555):
        raise FontFormatError('Zeus_Fonts.555 не соответствует Zeus_Fonts.sg3')


def decode_record(sg3: bytes, p555: bytes, rec_idx: int):
    Image, _, _ = _pil()
    o = IMAGE_BASE + rec_idx * RECORD_SIZE
    off, ln, _ = struct.unpack_from('<III', sg3, o)
    w, h = struct.unpack_from('<hh', sg3, o + 20)
    typ, = struct.unpack_from('<H', sg3, o + 50)
    raw = p555[off:off + ln]
    img = Image.new('RGBA', (max(1, w), max(1, h)), (0, 0, 0, 0))
    if w <= 0 or h <= 0 or ln <= 0:
        return img, w, h, typ
    px = img.load()
    npix = w * h
    if typ & 0xFF00:
        pos = idx = 0
        while pos < len(raw) and idx < npix:
            c = raw[pos]
            pos += 1
            if c == 0xFF:
                if pos >= len(raw):
                    break
                idx += raw[pos]
                pos += 1
            else:
                for _ in range(c):
                    if pos + 1 >= len(raw):
                        break
                    v = raw[pos] | (raw[pos + 1] << 8)
                    pos += 2
                    if v != 0xF81F and idx < npix:
                        px[idx % w, idx // w] = _expand555(v)
                    idx += 1
    else:
        for idx in range(min(npix, len(raw) // 2)):
            v = raw[idx * 2] | (raw[idx * 2 + 1] << 8)
            if v != 0xF81F:
                px[idx % w, idx // w] = _expand555(v)
    return img, w, h, typ


def encode_rle_rows(img) -> bytes:
    w, h = img.size
    px = img.load()
    out = bytearray()
    for y in range(h):
        x = 0
        while x < w:
            if px[x, y][3] < 128:
                run = 0
                while x < w and px[x, y][3] < 128 and run < 254:
                    run += 1
                    x += 1
                out += bytes((0xFF, run))
            else:
                start = x
                run = 0
                while x < w and px[x, y][3] >= 128 and run < 127:
                    run += 1
                    x += 1
                out.append(run)
                for rx in range(start, start + run):
                    r, g, b, _ = px[rx, y]
                    v = _compress555(r, g, b)
                    if v == 0xF81F:  # reserved as transparent
                        v = 0xF81E
                    out += bytes((v & 0xFF, v >> 8))
    return bytes(out)


def font_profile(sg3: bytes, p555: bytes, font_idx: int) -> Dict:
    """Detect whether a font is 1-bit black; pick colour style and RLE type."""
    r0 = FIRST_FONT_RECORD + font_idx * SLOTS
    colours = set()
    for slot in (0, 4, 14, 26, 27, 30, 33, 38, 40):  # a e o A B E H M O
        im, _, _, _ = decode_record(sg3, p555, r0 + slot)
        for c in im.getdata():
            if c[3] >= 128:
                colours.add(c[:3])
    if len(colours) <= 2:
        style = 'mono_black'
    elif font_idx in (3, 10, 13, 15):
        style = 'bright_gold'
    elif font_idx == 4:
        style = 'bright_green'
    elif font_idx in (5, 6):
        style = 'title_bright'
    elif font_idx in (12, 16):
        style = 'bright_white'
    else:
        style = 'dark_navy'
    return {
        'font_idx': font_idx,
        'engine_h': engine_base_h(font_idx),
        'style': style,
        'rle_type': 0x0114 if font_idx in (0, 9) else 0x0100,
    }


def render_glyph(ttf_path: str, ch: str, prof: Dict, byte_val: int, cache: Dict):
    Image, ImageDraw, ImageFont = _pil()
    eh = prof['engine_h']
    fg_top, fg_bot, shadow = STYLES[prof['style']]

    if eh >= 20:
        desc_room = 3
        cap_target = eh - desc_room - 2
    elif eh >= 11:
        desc_room = 1
        cap_target = eh - desc_room - 1
    else:
        desc_room = 1
        cap_target = eh - desc_room
    y_base = eh - desc_room

    ss = 4  # supersampling factor
    key = (ttf_path, cap_target)
    if key not in cache:
        probe_size = max(24, cap_target * ss * 2)
        probe = ImageFont.truetype(ttf_path, probe_size)
        rbb = probe.getbbox('H')
        ref_h = max(1, rbb[3] - rbb[1])
        size = max(16, int(round(probe_size * (cap_target * ss) / ref_h)))
        cache[key] = ImageFont.truetype(ttf_path, size)
    font = cache[key]
    font_size = font.size

    ref_bottom = font.getbbox('H')[3]
    ch_bb = font.getbbox(ch)
    if not ch_bb or ch_bb[2] <= ch_bb[0]:
        return Image.new('RGBA', (max(3, cap_target // 2), eh), (0, 0, 0, 0))

    pad = font_size
    canv = Image.new('L', ((ch_bb[2] - ch_bb[0]) + pad * 2, (ch_bb[3] - ch_bb[1]) + pad * 2), 0)
    ImageDraw.Draw(canv).text((pad - ch_bb[0], pad), ch, font=font, fill=255)
    baseline_4x = pad + ref_bottom
    ink_left_4x = pad
    ink_right_4x = pad + (ch_bb[2] - ch_bb[0])

    # Taller glyphs for accented letters so the engine lift keeps the baseline.
    if byte_val in POLISH_BYTES:
        extra_top = 2
    elif ch in DIACRITIC_CHARS and byte_val >= 0x80:
        extra_top = 2 if eh <= 11 else 4
    else:
        extra_top = 0
    out_h = eh + extra_top
    dy = engine_y_shift(byte_val, out_h, prof['font_idx'])
    out_base_y = y_base + dy
    top_4x = baseline_4x - out_base_y * ss
    out_w = max(2, int(round((ink_right_4x - ink_left_4x) / ss)))

    region = Image.new('L', (out_w * ss, out_h * ss), 0)
    region.paste(canv, (-ink_left_4x, -top_4x))
    gray = region.resize((out_w, out_h), Image.LANCZOS)
    gpx = gray.load()
    thr = 62 if eh >= 11 else 70

    fg = Image.new('RGBA', (out_w, out_h), (0, 0, 0, 0))
    fpx = fg.load()
    grad_top = dy + max(0, y_base - cap_target)
    grad_span = max(1, cap_target)
    for y in range(out_h):
        t = max(0.0, min(1.0, (y - grad_top) / grad_span))
        col = tuple(int(fg_top[i] * (1 - t) + fg_bot[i] * t) for i in range(3))
        for x in range(out_w):
            if gpx[x, y] >= thr:
                fpx[x, y] = col + (255,)

    right_gap = 2 if eh >= 20 else 1
    bb = fg.getbbox()
    if not bb:
        return Image.new('RGBA', (max(3, cap_target // 2), out_h), (0, 0, 0, 0))
    cropped = fg.crop((bb[0], 0, bb[2], out_h))
    # Width depends only on the foreground, so styles with and without a shadow
    # produce glyphs of the same width (the shadow sits in the right gap).
    final = Image.new('RGBA', (cropped.width + right_gap, out_h), (0, 0, 0, 0))
    if shadow:
        spx = final.load()
        cpx = cropped.load()
        for y in range(out_h):
            for x in range(cropped.width):
                if cpx[x, y][3] >= 128:
                    spx[x + 1, min(out_h - 1, y + 1)] = shadow + (255,)
    final.alpha_composite(cropped, (0, 0))
    return final


def glyph_set() -> List[Tuple[str, int, int]]:
    """(character, 1-based slot, byte value) for every glyph the builder renders."""
    out = [(ch, slot, ord(ch)) for ch, slot in charmap.ASCII_SLOTS.items()]
    out += [(ch, slot, byte) for ch, (slot, byte) in charmap.UNIQUE_CYR.items()]
    return out


def build_fonts(sg3: bytes, p555: bytes, ttf_path: str) -> Tuple[bytes, bytes]:
    """Return (new sg3, new 555) built from original font files and a TrueType font."""
    check_format(sg3, p555)
    cache: Dict = {}
    replacements = {}
    for f in range(FONTS):
        prof = font_profile(sg3, p555, f)
        r0 = FIRST_FONT_RECORD + f * SLOTS
        for ch, slot, byte in glyph_set():
            replacements[r0 + slot - 1] = (render_glyph(ttf_path, ch, prof, byte, cache), prof['rle_type'])

    new_sg3 = bytearray(sg3)
    new_555 = bytearray(p555[:SYS_END_OFFSET])
    for k in range(FIRST_FONT_RECORD, NUM_RECORDS + 1):
        o = IMAGE_BASE + k * RECORD_SIZE
        old_off, old_len, _ = struct.unpack_from('<III', sg3, o)
        new_off = len(new_555)
        if k in replacements:
            img, rle_type = replacements[k]
            blob = encode_rle_rows(img)
            new_555.extend(blob)
            struct.pack_into('<III', new_sg3, o, new_off, len(blob), len(blob))
            struct.pack_into('<hh', new_sg3, o + 20, img.width, img.height)
            struct.pack_into('<H', new_sg3, o + 50, rle_type)
        else:
            new_555.extend(p555[old_off:old_off + old_len])
            struct.pack_into('<I', new_sg3, o, new_off)

    # Header: total size at +28, .555 payload size at +32 (both exclude the 4-byte header).
    fs555 = len(new_555) - 4
    fs_ext = struct.unpack_from('<I', sg3, 36)[0]
    struct.pack_into('<II', new_sg3, 28, fs555 + fs_ext, fs555)
    check_format(bytes(new_sg3), bytes(new_555))
    return bytes(new_sg3), bytes(new_555)


PREVIEW_LINES = [
    (5, 'Зевс и Посейдон', (36, 98, 148)),
    (1, 'Файл  Опции  Справка  Выход  (File Options Help)', (105, 168, 210)),
    (1, 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ', (105, 168, 210)),
    (1, 'абвгдеёжзийклмнопрстуфхцчшщъыьэюя 0123456789', (105, 168, 210)),
    (3, 'Новое приключение - Съешь ещё этих булок!', (105, 168, 210)),
    (7, 'Население: 1250 | Драхмы: 4500 | Щит, Ёж, Юг', (105, 168, 210)),
    (12, 'Событие: Гидра в городе! Перейти к месту события.', (32, 92, 138)),
    (0, 'Советник: постройте жильё, колодец и агору.', (226, 212, 180)),
]


def render_preview(sg3: bytes, p555: bytes, table: bytes, out_png: str, lines=None, zoom: int = 2) -> None:
    """Draw sample text with the built fonts the way the engine places glyphs."""
    Image, _, _ = _pil()
    lines = lines or PREVIEW_LINES

    def base_h(fidx):
        return decode_record(sg3, p555, FIRST_FONT_RECORD + fidx * SLOTS + 33)[2]  # 'H'

    width = 560
    height = 14 + sum(base_h(f) + 13 for f, _, _ in lines)
    canv = Image.new('RGBA', (width, height), (25, 35, 50, 255))
    y = 14
    for fidx, text, bg in lines:
        bh = base_h(fidx)
        canv.paste(Image.new('RGBA', (width, bh + 12), bg + (255,)), (0, y - 5))
        x = 10
        r0 = FIRST_FONT_RECORD + fidx * SLOTS
        for b in charmap.encode_ru(text):
            if b == 0x20:
                x += max(4, bh // 3)
                continue
            slot = table[b]
            if slot == 0:
                continue
            im, w, h, _ = decode_record(sg3, p555, r0 + slot - 1)
            canv.alpha_composite(im, (x, max(0, y - engine_y_shift(b, h, fidx))))
            x += w
        y += bh + 13
    canv.resize((width * zoom, height * zoom), Image.NEAREST).save(out_png)
