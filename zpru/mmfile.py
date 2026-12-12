"""Zeus_MM.eng: encyclopedia, help pages, tutorial and campaign messages.

Layout:
  0x00..0x0C  signature "Zeus MM file."
  0x18..      1000 records of 80 bytes; bytes 68..79 of a record hold three u32
              pointers (title, subtitle, body) relative to the string pool
  0x13898..   string pool: NUL-terminated strings

Text inside the strings uses engine tags: @P new paragraph, @L new line, @<number>
a link to the entry with that number (the word glued to it is the link text, with
'&' standing for a space inside the link).
"""
from __future__ import annotations

import struct
from typing import Dict, List

SIGNATURE = b'Zeus MM file.'
TBL_START = 0x18
MAX_RECS = 1000
REC_SIZE = 80
PTR_AT = 68
POOL_START = TBL_START + MAX_RECS * REC_SIZE  # 0x13898


class FormatError(Exception):
    pass


class MMFile:
    def __init__(self, data: bytes):
        if data[:len(SIGNATURE)] != SIGNATURE or len(data) < POOL_START:
            raise FormatError('это не MM-файл Zeus')
        self.head = data[:POOL_START]
        self.strings: List[bytes] = []
        self.offsets: List[int] = []
        pos = POOL_START
        while True:
            end = data.find(b'\x00', pos)
            if end < 0:
                break
            self.offsets.append(pos - POOL_START)
            self.strings.append(data[pos:end])
            pos = end + 1
        self.pool_tail = data[pos:]
        self.records = []
        for k in range(MAX_RECS):
            o = TBL_START + k * REC_SIZE + PTR_AT
            self.records.append(struct.unpack_from('<3I', data, o))

    def texts(self) -> List[str]:
        return [s.decode('cp1252', errors='replace') for s in self.strings]

    def roles(self) -> Dict[int, str]:
        """String index -> 'entry_<record>_<title|subtitle|body>' for the first record using it."""
        by_off = {o: i for i, o in enumerate(self.offsets)}
        out: Dict[int, str] = {}
        for k, ptrs in enumerate(self.records):
            for p, role in zip(ptrs, ('title', 'subtitle', 'body')):
                if p and p in by_off:
                    out.setdefault(by_off[p], f'entry_{k}_{role}')
        return out

    def build(self, replacements: Dict[int, bytes]) -> bytes:
        by_off = {o: i for i, o in enumerate(self.offsets)}
        pool = bytearray()
        new_off = []
        for i, raw in enumerate(self.strings):
            new_off.append(len(pool))
            pool.extend(replacements.get(i, raw))
            pool.append(0)
        out = bytearray(self.head)
        for k, ptrs in enumerate(self.records):
            o = TBL_START + k * REC_SIZE + PTR_AT
            new = [new_off[by_off[p]] if p in by_off else p for p in ptrs]
            struct.pack_into('<3I', out, o, *new)
        out.extend(pool)
        out.extend(self.pool_tail)
        return bytes(out)
