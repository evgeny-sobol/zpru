"""Export translatable strings of the player's original game files to CSV templates."""
from __future__ import annotations

import os
import re
from typing import Dict, List

from . import align, csvio, linefiles
from .csvio import Row
from .game import EVENTMSG, MM, TEXT, Game
from .mmfile import MMFile
from .textfile import TextFile

_FILE_RE = re.compile(r'\.(wav|mp3|bik|sg3|555|bmp|jpg|txt|eng|pak|sav|map|set|exe|dll)$', re.I)


def _ui_translatable(text: str) -> bool:
    s = text.strip()
    if not s or not any('A' <= c <= 'Z' or 'a' <= c <= 'z' for c in s):
        return False
    return not _FILE_RE.search(s)


def export_text(data: bytes) -> List[Row]:
    tf = TextFile(data)
    groups = tf.cell_groups()
    rows = []
    for i, text in enumerate(tf.texts()):
        if _ui_translatable(text):
            g = groups.get(i)
            rows.append(Row(str(i), f'group_{g[0]}_cell_{g[1]}' if g else 'unreferenced', text, None))
    return rows


def export_mm(data: bytes) -> List[Row]:
    mf = MMFile(data)
    roles = mf.roles()
    return [Row(str(i), roles.get(i, f'pool_{i}'), t, None)
            for i, t in enumerate(mf.texts()) if t.strip()]


def export_all(game: Game) -> Dict[str, List[Row]]:
    out = {
        'zeus_text_ui.csv': export_text(game.read_original(TEXT)),
        'zeus_mm_help.csv': export_mm(game.read_original(MM)),
    }
    if os.path.exists(game.path(EVENTMSG)):
        out['zeus_eventmsg.csv'] = linefiles.export_eventmsg(game.read_original(EVENTMSG))
    adv = []
    for rel in game.adventure_files():
        adv += linefiles.export_adventure(game.read_original(rel), rel.replace('/', '\\'))
    out['zeus_adventures.csv'] = adv
    return out


def carry_over(new: List[Row], old: List[Row]) -> int:
    """Fill translations in `new` from `old`.

    Rows are matched by text in file order (the same alignment the installer
    uses), so repeated English strings keep their own translations and rows left
    empty on purpose stay empty.
    """
    order = {id(r): k for k, r in enumerate(old)}
    res = align.align(old, [r.source for r in new], pos=lambda r: order[id(r)],
                      same=lambda t, r: t == r.source, numbers=True)
    n = 0
    for i, r in res.matches.items():
        if r.translation is not None:
            new[i].translation = r.translation
            n += 1
    for i, t in res.adapted.items():
        new[i].translation = t.strip()
        n += 1
    return n


def write_all(rows: Dict[str, List[Row]], out_dir: str) -> None:
    for name, rs in rows.items():
        csvio.write_rows(os.path.join(out_dir, name), rs)
