"""Command line: python -m zpru <command> ..."""
from __future__ import annotations

import argparse
import os
import sys

from . import check, csvio, exe, export, fonts, game, interactive

# Folder with translation/ and fonts/: the repository, or the unpacked bundle of
# the standalone installer built by PyInstaller.
REPO = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_CSV = os.path.join(REPO, 'translation')
DEFAULT_FONT = os.path.join(REPO, 'fonts', 'VictorMono-Regular.ttf')


def _add_game(p: argparse.ArgumentParser) -> None:
    p.add_argument('--game', required=True, help='папка игры (та, где лежит Zeus.exe)')


def _add_build_opts(p: argparse.ArgumentParser) -> None:
    p.add_argument('--csv', default=DEFAULT_CSV, help='папка с CSV-файлами перевода (по умолчанию translation/)')
    p.add_argument('--font', default=DEFAULT_FONT, help='шрифт TrueType/OpenType для букв (по умолчанию Victor Mono)')
    p.add_argument('--no-fonts', action='store_true', help='не трогать DATA/Zeus_Fonts.*')
    p.add_argument('--adopt-current', action='store_true',
                   help='если файл игры изменился после прошлой установки, считать текущий файл оригиналом')
    p.add_argument('--allow-unknown-fonts', action='store_true',
                   help='собирать шрифты, даже если DATA/Zeus_Fonts.* не совпадают с известными оригиналами')


def cmd_install(a) -> int:
    rep = game.Report()
    g = game.Game(a.game)
    files = game.build(g, a.csv, None if a.no_fonts else a.font, rep, a.adopt_current, a.allow_unknown_fonts)
    game.install(g, files, rep)
    print(f'Готово. Предупреждений: {len(rep.warnings)}.')
    return 0


def cmd_build(a) -> int:
    rep = game.Report()
    g = game.Game(a.game)
    files = game.build(g, a.csv, None if a.no_fonts else a.font, rep, a.adopt_current, a.allow_unknown_fonts)
    for rel, data in files.items():
        p = os.path.join(a.out, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(data)
    print(f'Записано файлов: {len(files)} в {os.path.abspath(a.out)} (папка игры не изменена).')
    return 0


def cmd_uninstall(a) -> int:
    rep = game.Report()
    game.uninstall(game.Game(a.game), rep, a.force)
    return 1 if rep.errors else 0


def cmd_check(a) -> int:
    errors, warnings, stats = check.check_dir(csvio.load_dir(a.csv))
    for name, (done, total) in stats.items():
        print(f'{name}: переведено {done} из {total} строк')
    if a.verbose:
        for w in warnings:
            print('ПРЕДУПРЕЖДЕНИЕ: ' + w)
    elif warnings:
        print(f'Предупреждений: {len(warnings)}; запустите с --verbose, чтобы увидеть их')
    for e in errors:
        print('ОШИБКА: ' + e)
    print('OK' if not errors else f'Ошибок: {len(errors)}')
    return 1 if errors else 0


def cmd_export(a) -> int:
    g = game.Game(a.game)
    rows = export.export_all(g)
    if a.keep:
        old = csvio.load_dir(a.keep)
        for name, rs in rows.items():
            if name in old:
                n = export.carry_over(rs, old[name])
                print(f'{name}: перенесено переводов из {a.keep}: {n}')
    export.write_all(rows, a.out)
    for name, rs in rows.items():
        print(f'{name}: строк {len(rs)}')
    print(f'CSV-файлы записаны в {os.path.abspath(a.out)}')
    return 0


def cmd_preview_font(a) -> int:
    g = game.Game(a.game)
    sg3 = g.read_original(game.FONT_SG3)
    p555 = g.read_original(game.FONT_555)
    new_sg3, new_555 = fonts.build_fonts(sg3, p555, a.font)
    lines = None
    if a.text:
        lines = [(f, a.text, bg) for f, _, bg in fonts.PREVIEW_LINES]
    fonts.render_preview(new_sg3, new_555, g.glyph_table(), a.out, lines)
    print(f'Сохранено: {os.path.abspath(a.out)}')
    return 0


def _setup_output() -> None:
    """Messages are Russian: a console handles them natively, but redirected
    output would use the ANSI code page and fail, so switch it to UTF-8."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if stream.isatty():
                stream.reconfigure(errors='replace')
            else:
                stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError, OSError):
            pass


def main(argv=None) -> int:
    _setup_output()
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        # Started by double-click (or without arguments): guided mode.
        return interactive.run(DEFAULT_CSV, DEFAULT_FONT)

    prog = os.path.basename(sys.executable) if getattr(sys, 'frozen', False) else 'python -m zpru'
    ap = argparse.ArgumentParser(prog=prog,
                                 description='Русификатор Zeus: Master of Olympus + Poseidon')
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('install', help='собрать перевод из файлов вашей игры и установить его')
    _add_game(p)
    _add_build_opts(p)
    p.set_defaults(func=cmd_install)

    p = sub.add_parser('build', help='собрать переведённые файлы в отдельную папку, не устанавливая')
    _add_game(p)
    _add_build_opts(p)
    p.add_argument('--out', required=True, help='папка для результата')
    p.set_defaults(func=cmd_build)

    p = sub.add_parser('uninstall', help='вернуть оригинальные английские файлы')
    _add_game(p)
    p.add_argument('--force', action='store_true', help='восстановить даже файлы, изменённые после установки')
    p.set_defaults(func=cmd_uninstall)

    p = sub.add_parser('check', help='проверить CSV-файлы перевода')
    p.add_argument('--csv', default=DEFAULT_CSV)
    p.add_argument('--verbose', '-v', action='store_true')
    p.set_defaults(func=cmd_check)

    p = sub.add_parser('export', help='выгрузить оригинальные английские строки в новые CSV-файлы')
    _add_game(p)
    p.add_argument('--out', required=True, help='папка для CSV-файлов')
    p.add_argument('--keep', help='папка с готовыми CSV-файлами, переводы из которых нужно перенести')
    p.set_defaults(func=cmd_export)

    p = sub.add_parser('preview-font', help='нарисовать PNG-превью шрифтов игры, собранных из TTF')
    _add_game(p)
    p.add_argument('--font', default=DEFAULT_FONT)
    p.add_argument('--out', default='font_preview.png')
    p.add_argument('--text', help='свой текст для превью во всех шрифтах')
    p.set_defaults(func=cmd_preview_font)

    a = ap.parse_args(argv)
    try:
        return a.func(a)
    except (game.InstallError, fonts.FontFormatError, exe.ExeError, FileNotFoundError, ValueError) as e:
        print(f'ОШИБКА: {e}', file=sys.stderr)
        return 2
