"""Plain-text game files: Model/Zeus eventmsg.txt and Adventures/<name>/<name>.txt.

Both are cp1252 text where translatable values sit inside double quotes:

  eventmsg:    PHRASE_some_key    "Text of the message"
  adventures:  Adventure_Title="The Odyssey"

An adventure value may span several lines: the first line holds `Key="...`, the
last one ends with `..."`. Such lines are exported whole (context `line`) and the
translation must keep the key and the delimiter quotes. Inside single-line
values a double quote would end the string early, so it is replaced by `'`.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

from . import align, charmap
from .csvio import Row

ENC = 'cp1252'
_EVENT_RE = re.compile(r'^(\S+)\s+"([^"]*)"')
_EVENT_BRE = re.compile(rb'^(\s*\S+\s+)"([^"]*)"(.*)$', re.S)
_ADV_RE = re.compile(r'^([^"]+)"([^"]*)"')
_ADV_BRE = re.compile(rb'^([^"]*)"([^"]*)"(.*)$', re.S)


def _eol(line: bytes) -> bytes:
    if line.endswith(b'\r\n'):
        return b'\r\n'
    if line.endswith(b'\n') or line.endswith(b'\r'):
        return line[-1:]
    return b''


def split_lines(data: bytes) -> Tuple[List[bytes], List[str]]:
    lines = data.splitlines(keepends=True)
    return lines, [ln.decode(ENC, errors='replace') for ln in lines]


# ---- eventmsg ----

def export_eventmsg(data: bytes) -> List[Row]:
    rows = []
    for no, text in enumerate(split_lines(data)[1], 1):
        s = text.lstrip()
        if not s or s.startswith(';'):
            continue
        m = _EVENT_RE.match(s)
        if m and m.group(2).strip():
            rows.append(Row(str(no), m.group(1), m.group(2), None))
    return rows


def _event_same(text: str, row: Row) -> bool:
    m = _EVENT_RE.match(text.lstrip())
    return bool(m) and m.group(1) == row.context and m.group(2) == row.source


def apply_eventmsg(data: bytes, rows: List[Row]) -> Tuple[bytes, align.AlignResult]:
    lines, texts = split_lines(data)
    res = align.align(rows, texts, pos=lambda r: int(r.id) - 1, same=_event_same)
    tr = align.translations(res)
    out = bytearray()
    for i, line in enumerate(lines):
        if i in tr:
            m = _EVENT_BRE.match(line)
            enc = charmap.encode_ru(tr[i]).replace(b'"', b"'")
            out.extend(m.group(1) + b'"' + enc + b'"' + m.group(3))
        else:
            out.extend(line)
    return bytes(out), res


# ---- adventures ----

def export_adventure(data: bytes, rel: str) -> List[Row]:
    rows = []
    for no, text in enumerate(split_lines(data)[1], 1):
        s = text.lstrip()
        if not s or s.startswith(';') or s.startswith('//'):
            continue
        m = _ADV_RE.match(s)
        if m:
            if m.group(2).strip():
                rows.append(Row(f'{rel}:{no}', m.group(1).strip() or 'quoted', m.group(2), None))
        elif any('A' <= c <= 'Z' or 'a' <= c <= 'z' for c in s):
            body = s.rstrip('\r\n')
            if not (body.startswith('[') and body.rstrip().endswith(']')):
                rows.append(Row(f'{rel}:{no}', 'line', body, None))
    return rows


def _adv_same(text: str, row: Row) -> bool:
    s = text.lstrip()
    if row.context == 'line':
        return s.rstrip('\r\n') == row.source
    m = _ADV_RE.match(s)
    return bool(m) and m.group(1).strip() == row.context and m.group(2) == row.source


def apply_adventure(data: bytes, rows: List[Row]) -> Tuple[bytes, align.AlignResult, List[str]]:
    """Returns (new data, alignment, errors)."""
    lines, texts = split_lines(data)
    res = align.align(rows, texts, pos=lambda r: int(r.id.rsplit(':', 1)[1]) - 1, same=_adv_same)
    tr = align.translations(res)
    errors = []
    out = bytearray()
    for i, line in enumerate(lines):
        if i not in tr:
            out.extend(line)
            continue
        row = res.matches[i]
        if row.context == 'line':
            # Whole line of a multi-line value: written verbatim, quotes included.
            if row.source.count('"') != tr[i].count('"'):
                errors.append(f'{row.id}: в переводе должно остаться ровно столько двойных кавычек, '
                              f'сколько в исходной строке: {row.source.count(chr(34))}')
                out.extend(line)
                continue
            lead = texts[i][:len(texts[i]) - len(texts[i].lstrip())].encode(ENC)
            out.extend(lead + charmap.encode_ru(tr[i]) + _eol(line))
        else:
            m = _ADV_BRE.match(line)
            enc = charmap.encode_ru(tr[i]).replace(b'"', b"'")
            out.extend(m.group(1) + b'"' + enc + b'"' + m.group(3))
    return bytes(out), res, errors


def group_adventure_rows(rows: List[Row]) -> Dict[str, List[Row]]:
    """Group rows by their file, as a game-relative path with forward slashes."""
    out: Dict[str, List[Row]] = {}
    for r in rows:
        rel = r.id.rsplit(':', 1)[0].replace('\\', '/')
        out.setdefault(rel, []).append(r)
    return out
