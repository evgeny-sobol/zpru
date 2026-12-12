"""Validate translation CSV files without touching the game."""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Tuple

from . import charmap
from .csvio import Row

# Tokens that must survive translation unchanged, per CSV.
_PRINTF = r'%%|%[-+0#]*\d*(?:\.\d+)?[sdiuxXfc]'
_BRACKET = r'\[[A-Za-z_0-9]+\]'
STRICT = {
    'zeus_text_ui.csv': _PRINTF,
    'zeus_mm_help.csv': r'@\d+',          # links to other entries
    'zeus_eventmsg.csv': _BRACKET + '|' + _PRINTF,
    'zeus_adventures.csv': _BRACKET,
}
# Layout tags: a different count only changes paragraphs, so it is a warning.
SOFT = r'@[A-Z]'
QUOTED = ('zeus_eventmsg.csv', 'zeus_adventures.csv')


def check_rows(name: str, rows: List[Row]) -> Tuple[List[str], List[str]]:
    errors, warnings = [], []
    strict = re.compile(STRICT.get(name, _PRINTF))
    soft = re.compile(SOFT)
    seen = set()
    for r in rows:
        if r.id in seen:
            errors.append(f'{name}:{r.id}: повторяющийся id')
        seen.add(r.id)
        if r.translation is None:
            continue
        tr = r.final
        a, b = Counter(strict.findall(r.source)), Counter(strict.findall(tr))
        if a != b:
            errors.append(f'{name}:{r.id}: подстановки не совпадают: не хватает {dict(a - b)}, лишние {dict(b - a)}')
        a, b = Counter(soft.findall(r.source)), Counter(soft.findall(tr))
        if a != b:
            warnings.append(f'{name}:{r.id}: теги разметки не совпадают: в оригинале {dict(a - b)}, в переводе {dict(b - a)}')
        bad = sorted({c for c in tr if not charmap.is_supported(c)})
        if bad:
            errors.append(f'{name}:{r.id}: неподдерживаемые символы {"".join(bad)!r} (будут показаны как ?)')
        ascii_tr = charmap.encode_ru(tr).decode('latin-1')
        # In Zeus_MM.eng '@' starts a tag and '&' is a space inside link text.
        tokens = '@&' if name == 'zeus_mm_help.csv' else ''
        nodraw = Counter(c for c in ascii_tr
                         if ord(c) < 128 and c not in charmap.DRAWABLE_ASCII and c not in tokens)
        nodraw_src = Counter(c for c in r.source if ord(c) < 128 and c not in charmap.DRAWABLE_ASCII)
        extra = nodraw - nodraw_src
        if extra:
            warnings.append(f'{name}:{r.id}: символы, которых нет в шрифтах игры: {"".join(sorted(extra))!r}')
        if name in QUOTED:
            if r.context == 'line':
                if tr.count('"') != r.source.count('"'):
                    errors.append(f'{name}:{r.id}: должно остаться ровно {r.source.count(chr(34))} '
                                  f'двойных кавычек (ключ и границы строки)')
            elif '"' in tr:
                warnings.append(f'{name}:{r.id}: двойные кавычки внутри значения будут заменены на \'')
        if len(r.source) <= 20 and len(tr) > max(2 * len(r.source), len(r.source) + 8):
            warnings.append(f'{name}:{r.id}: короткая надпись выросла с {len(r.source)} до {len(tr)} символов')
    return errors, warnings


def check_dir(data: Dict[str, List[Row]]) -> Tuple[List[str], List[str], Dict[str, Tuple[int, int]]]:
    errors, warnings, stats = [], [], {}
    for name, rows in data.items():
        e, w = check_rows(name, rows)
        errors += e
        warnings += w
        stats[name] = (sum(1 for r in rows if r.translation is not None), len(rows))
    return errors, warnings, stats
