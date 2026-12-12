"""Double-click mode: find the game, ask what to do, keep the window open."""
from __future__ import annotations

import os
import sys
from typing import List

from . import exe, fonts, game

GOG_GAME_ID = '1207659039'
COMMON_PATHS = [
    r'C:\GOG Games\Zeus and Poseidon',
    r'C:\Program Files (x86)\GOG Galaxy\Games\Zeus and Poseidon',
    r'C:\Program Files\GOG Galaxy\Games\Zeus and Poseidon',
    r'C:\Program Files (x86)\GOG.com\Zeus and Poseidon',
]


def _is_game(path: str) -> bool:
    return bool(path) and os.path.isfile(os.path.join(path, game.EXE)) \
        and os.path.isfile(os.path.join(path, game.TEXT))


def _registry_paths() -> List[str]:
    try:
        import winreg
    except ImportError:
        return []
    out = []
    for key in (rf'SOFTWARE\WOW6432Node\GOG.com\Games\{GOG_GAME_ID}', rf'SOFTWARE\GOG.com\Games\{GOG_GAME_ID}'):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as k:
                out.append(winreg.QueryValueEx(k, 'PATH')[0])
        except OSError:
            pass
    return out


def find_game() -> List[str]:
    """Candidate game folders, most likely first."""
    here = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else sys.argv[0]))
    cands = [here, os.getcwd()] + _registry_paths() + COMMON_PATHS
    seen, out = set(), []
    for c in cands:
        key = os.path.normcase(os.path.abspath(c))
        if key not in seen and _is_game(c):
            seen.add(key)
            out.append(os.path.abspath(c))
    return out


def _ask_game() -> str:
    found = find_game()
    if found:
        print(f'Найдена папка игры: {found[0]}')
        ans = input('Нажмите Enter, чтобы использовать её, или вставьте путь к другой папке: ').strip().strip('"')
        path = ans or found[0]
    else:
        print('Папку игры не удалось найти автоматически.')
        path = input('Вставьте путь к папке Zeus and Poseidon (той, где лежит Zeus.exe): ').strip().strip('"')
    while not _is_game(path):
        print(f'В папке "{path}" нет Zeus.exe и Zeus_Text.eng.')
        path = input('Папка игры: ').strip().strip('"')
    return path


def _choose(installed: bool) -> str:
    if installed:
        print('\nРусификатор уже установлен в эту папку.')
        print('  1 - переустановить / обновить русификатор')
        print('  2 - удалить русификатор (вернуть английскую версию)')
        print('  0 - выход')
        options = {'1': 'install', '2': 'uninstall', '0': 'exit'}
    else:
        print('\n  1 - установить русификатор')
        print('  0 - выход')
        options = {'1': 'install', '0': 'exit'}
    while True:
        ans = input('Ваш выбор: ').strip()
        if ans in options:
            return options[ans]


def run(default_csv: str, default_font: str) -> int:
    print('Zeus: Master of Olympus + Poseidon - русификатор\n')
    code = 1
    try:
        g = game.Game(_ask_game())
        action = _choose(bool(g.manifest['files']))
        if action == 'exit':
            return 0
        rep = game.Report()
        print('Перед продолжением закройте игру.\n')
        if action == 'install':
            files = game.build(g, default_csv, default_font, rep)
            game.install(g, files, rep)
            print('\nГотово. Можно запускать игру.' if not rep.warnings
                  else f'\nГотово, предупреждений: {len(rep.warnings)}. Можно запускать игру.')
        else:
            game.uninstall(g, rep)
        code = 1 if rep.errors else 0
    except PermissionError as e:
        print(f'\nОШИБКА: нет прав на запись в {e.filename}.')
        print('Закройте игру, затем щёлкните по установщику правой кнопкой мыши '
              'и выберите "Запуск от имени администратора".')
    except (game.InstallError, fonts.FontFormatError, exe.ExeError, OSError) as e:
        print(f'\nОШИБКА: {e}')
    except (KeyboardInterrupt, EOFError):
        print('\nОтменено.')
    finally:
        try:
            input('\nНажмите Enter, чтобы закрыть окно.')
        except (KeyboardInterrupt, EOFError):
            pass
    return code
