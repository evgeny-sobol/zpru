"""Locate and verify the glyph lookup table inside Zeus.exe.

The table maps a text byte to a 1-based glyph slot. In the GOG build it lives at
file offset 0x23BE0C (VA 0x0063BE0C). Other builds may move it, so the table is
found by its Latin/digit layout and then checked against the Cyrillic mapping.
"""
from __future__ import annotations

from . import charmap

KNOWN_TABLE_OFFSET = 0x23BE0C
TABLE_SIZE = 256


class ExeError(Exception):
    pass


def _looks_like_table(data: bytes, off: int) -> bool:
    if off < 0 or off + TABLE_SIZE > len(data):
        return False
    for ch, slot in charmap.ASCII_SLOTS.items():
        if data[off + ord(ch)] != slot:
            return False
    return True


def find_glyph_table(exe: bytes) -> bytes:
    """Return the 256-byte glyph table of Zeus.exe, or raise ExeError."""
    if _looks_like_table(exe, KNOWN_TABLE_OFFSET):
        off = KNOWN_TABLE_OFFSET
    else:
        # The table starts 0x61 bytes before the run 1..26 used for 'a'..'z'.
        needle = bytes(range(1, 27))
        off = -1
        pos = exe.find(needle)
        while pos >= 0:
            if _looks_like_table(exe, pos - 0x61):
                off = pos - 0x61
                break
            pos = exe.find(needle, pos + 1)
        if off < 0:
            raise ExeError('в Zeus.exe не найдена таблица символов: эта сборка игры не поддерживается')
    table = exe[off:off + TABLE_SIZE]
    verify_table(table)
    return table


def verify_table(table: bytes) -> None:
    """Check that every Cyrillic byte of the charmap lands on its expected slot."""
    for ch, (slot, byte) in charmap.UNIQUE_CYR.items():
        if table[byte] != slot:
            raise ExeError(
                f'Zeus.exe сопоставляет байт 0x{byte:02X} ячейке {table[byte]}, ожидалась {slot} '
                f'(буква U+{ord(ch):04X}); эта сборка игры не поддерживается')
