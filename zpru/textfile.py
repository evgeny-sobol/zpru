"""Zeus_Text.eng: the UI string table.

Layout:
  0x00..0x0D  signature "Zeus textfile."
  0x10..0x1F  four u32 header values (kept as is)
  0x20..      two u32 lead values, then 998 (count, pointer) group pairs; the
              rest of the area up to 0x1F5C is kept as is
  0x1F5C..    string pool: NUL-terminated strings ("cells")

A group pointer is relative to 0x1F5C and must land on the first byte of a cell.
The game reads string k of a group by stepping over k NULs from that cell.
Groups may overlap. Strings can change length freely: all pointers are recomputed.
"""
from __future__ import annotations

import bisect
import struct
from typing import Dict, List, Optional, Tuple

SIGNATURE = b'Zeus textfile.'
LIST_START = 0x20
DATA_START = 0x1F5C


class FormatError(Exception):
    pass


class TextFile:
    def __init__(self, data: bytes):
        if data[:len(SIGNATURE)] != SIGNATURE or len(data) < DATA_START:
            raise FormatError('это не текстовый файл Zeus')
        self.head = data[:LIST_START]
        ndw = (DATA_START - LIST_START) // 4
        vals = struct.unpack_from('<%dI' % ndw, data, LIST_START)
        self.lead = vals[:2]
        npairs = (ndw - 2) // 2
        self.pairs: List[Tuple[int, int]] = [(vals[2 + 2 * k], vals[3 + 2 * k]) for k in range(npairs)]
        self.list_tail = data[LIST_START + 4 * (2 + 2 * npairs):DATA_START]

        self.cells: List[bytes] = []
        offsets: List[int] = []
        pos = DATA_START
        while True:
            end = data.find(b'\x00', pos)
            if end < 0:
                break
            offsets.append(pos - DATA_START)
            self.cells.append(data[pos:end])
            pos = end + 1
        self.pool_tail = data[pos:]

        # Resolve every group pointer to a cell index.
        by_off = {o: i for i, o in enumerate(offsets)}
        self.group_cell: List[Optional[int]] = []
        self.repaired: List[Tuple[int, int, int]] = []  # (group, bad pointer, cell used)
        for g, (count, ptr) in enumerate(self.pairs):
            idx = by_off.get(ptr)
            if idx is None and count > 0 and offsets and ptr <= offsets[-1]:
                # Pointer lands inside a string. Seen in files edited by a resolution
                # patcher that shifted some pointers by a byte; the intended string
                # is the next one.
                idx = bisect.bisect_left(offsets, ptr)
                self.repaired.append((g, ptr, idx))
            self.group_cell.append(idx)

    def texts(self) -> List[str]:
        return [c.decode('cp1252', errors='replace') for c in self.cells]

    def cell_groups(self) -> Dict[int, Tuple[int, int]]:
        """Cell index -> (group, index in group) of the first group that holds it."""
        out: Dict[int, Tuple[int, int]] = {}
        for g, ((count, _), start) in enumerate(zip(self.pairs, self.group_cell)):
            if start is None or not count:
                continue
            for k in range(count):
                c = start + k
                if c >= len(self.cells):
                    break
                out.setdefault(c, (g, k))
        return out

    def build(self, replacements: Dict[int, bytes]) -> bytes:
        pool = bytearray()
        new_off = []
        for i, raw in enumerate(self.cells):
            new_off.append(len(pool))
            pool.extend(replacements.get(i, raw))
            pool.append(0)
        out = bytearray(self.head)
        out.extend(struct.pack('<2I', *self.lead))
        for (count, ptr), start in zip(self.pairs, self.group_cell):
            out.extend(struct.pack('<2I', count, new_off[start] if start is not None else ptr))
        out.extend(self.list_tail)
        assert len(out) == DATA_START
        out.extend(pool)
        out.extend(self.pool_tail)
        return bytes(out)
