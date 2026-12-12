"""Match CSV rows to the strings of the player's own game files.

A row's id gives the expected position of its string in the reference (GOG)
files. Other copies of the game can differ slightly: a resolution patcher, for
example, removes a few empty strings from Zeus_Text.eng and so shifts every later
index. Rows are therefore matched by text, starting at the expected position and
following any shift found on the way, so nothing ends up on the wrong string.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence

from .csvio import Row

WINDOW = 64
_NUM = re.compile(r'\d+')


@dataclass
class AlignResult:
    matches: Dict[int, Row] = field(default_factory=dict)       # item index -> row
    adapted: Dict[int, str] = field(default_factory=dict)       # item index -> translation with numbers adapted
    missing: List[Row] = field(default_factory=list)            # translated rows not found
    shifted: int = 0                                            # rows found away from their expected position

    @property
    def translated(self) -> int:
        return sum(1 for r in self.matches.values() if r.translation is not None) + len(self.adapted)


def adapt_numbers(item: str, row: Row) -> Optional[str]:
    """Reuse a translation when the game string differs from the source only in numbers.

    Example: a patched game says "1920 x 1080 resolution" where the reference file
    says "1024 x 768 resolution"; the translation gets the game's numbers.
    """
    if row.translation is None or _NUM.sub('0', item) != _NUM.sub('0', row.source):
        return None
    src_nums = _NUM.findall(row.source)
    tr = row.final
    if _NUM.findall(tr) != src_nums:
        return None
    new_nums = iter(_NUM.findall(item))
    return _NUM.sub(lambda m: next(new_nums), tr)


def align(rows: Sequence[Row], items: Sequence[str], pos: Callable[[Row], int],
          same: Callable[[str, Row], bool], numbers: bool = False) -> AlignResult:
    res = AlignResult()
    used = set()
    delta = 0
    index_by_text: Optional[Dict[str, List[int]]] = None
    n = len(items)

    def free(i: int) -> bool:
        return 0 <= i < n and i not in used

    for row in sorted(rows, key=pos):
        expected = pos(row) + delta
        hit = expected if free(expected) and same(items[expected], row) else None
        if hit is None:
            for k in range(1, WINDOW + 1):
                for cand in (expected - k, expected + k):
                    if free(cand) and same(items[cand], row):
                        hit = cand
                        break
                if hit is not None:
                    break
        if hit is None:
            # Last resort: the source text occurs exactly once among unused items.
            if index_by_text is None:
                index_by_text = {}
                for i, t in enumerate(items):
                    index_by_text.setdefault(t, []).append(i)
            cands = [i for i in index_by_text.get(row.source, []) if free(i) and same(items[i], row)]
            if len(cands) == 1:
                hit = cands[0]
        if hit is not None:
            if hit != pos(row):
                res.shifted += 1
            delta = hit - pos(row)
            used.add(hit)
            res.matches[hit] = row
            continue
        if numbers and free(expected):
            adapted = adapt_numbers(items[expected], row)
            if adapted is not None:
                used.add(expected)
                res.adapted[expected] = adapted
                continue
        if row.translation is not None:
            res.missing.append(row)
    return res


def translations(res: AlignResult) -> Dict[int, str]:
    """Item index -> final translation text."""
    out = {i: r.final for i, r in res.matches.items() if r.translation is not None}
    out.update(res.adapted)
    return out
