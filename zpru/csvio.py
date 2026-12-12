"""Reading and writing translation CSV files.

Every CSV is UTF-8 (a BOM is accepted and written) with the columns
`id, context, source, russian`. Only `russian` is meant to be edited.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from typing import Dict, List, Optional

COLUMNS = ['id', 'context', 'source', 'russian']

# CSV file name -> what it translates
CSV_FILES = {
    'zeus_text_ui.csv': 'Zeus_Text.eng',
    'zeus_mm_help.csv': 'Zeus_MM.eng',
    'zeus_eventmsg.csv': 'Model/Zeus eventmsg.txt',
    'zeus_adventures.csv': 'Adventures/*/*.txt',
}


@dataclass
class Row:
    id: str
    context: str
    source: str
    translation: Optional[str]  # None when the row is not translated

    @property
    def final(self) -> Optional[str]:
        """Translation as it goes into the game.

        Surrounding whitespace is taken from the English source: the engine glues
        some fragments together and relies on those spaces, and translators tend
        to lose them.
        """
        if self.translation is None:
            return None
        src = self.source
        lead = src[:len(src) - len(src.lstrip())]
        trail = src[len(src.rstrip()):]
        return lead + self.translation.strip() + trail


def read_rows(path: str) -> List[Row]:
    rows = []
    with open(path, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        missing = [c for c in ('id', 'source') if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f'{path}: нет столбцов {missing}')
        col = 'russian' if 'russian' in reader.fieldnames else 'translation'
        for r in reader:
            tr = (r.get(col) or '')
            rows.append(Row(r['id'], r.get('context') or '', r['source'],
                            tr if tr.strip() else None))
    return rows


def write_rows(path: str, rows: List[Row]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([r.id, r.context, r.source, r.translation or ''])


def load_dir(csv_dir: str) -> Dict[str, List[Row]]:
    """Load every known CSV present in `csv_dir`."""
    out = {}
    for name in CSV_FILES:
        p = os.path.join(csv_dir, name)
        if os.path.exists(p):
            out[name] = read_rows(p)
    if not out:
        raise FileNotFoundError(f'в {csv_dir} нет CSV-файлов перевода')
    return out
