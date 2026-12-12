"""Build the standalone installer and the release archive.

Run from the repository root with the Python of .venv after
`pip install -r requirements-build.txt`:

    .venv\\Scripts\\python.exe scripts\\build_release.py

Produces:
    dist/zeus-ru-installer-<version>.zip
        zeus-ru-installer.exe   Python, Pillow, the translation and the font inside
        README.txt              short instructions for players
        licenses/               project license (MIT), licenses of the bundled font and components
"""
from __future__ import annotations

import importlib.metadata
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import zpru  # noqa: E402

NAME = 'zeus-ru-installer'
BUILD = os.path.join(ROOT, 'build')
DIST = os.path.join(ROOT, 'dist')

PLAYER_README = """\
Zeus: Master of Olympus + Poseidon - русификатор, версия {version}

1. Закройте игру.
2. Запустите zeus-ru-installer.exe.
3. Установщик сам найдёт папку игры GOG: нажмите Enter, чтобы согласиться,
   или вставьте путь к другой папке (той, где лежит Zeus.exe).
4. Выберите 1, чтобы установить русификатор. Запускайте игру.

Чтобы обновить или удалить русификатор, запустите установщик ещё раз.
Пункт 2 возвращает оригинальные английские файлы из папки _ru_backup,
которую установщик создаёт в папке игры.

Если игра установлена в C:\\Program Files (x86), щёлкните по установщику
правой кнопкой мыши и выберите "Запуск от имени администратора".

Файл не подписан цифровой подписью, поэтому Windows SmartScreen может
предупредить о неизвестном издателе: нажмите "Подробнее" -> "Выполнить
в любом случае".

Запуск из командной строки, собственный перевод и замена шрифта описаны
на странице проекта.
"""


def run_pyinstaller() -> str:
    import PyInstaller.__main__

    sep = os.pathsep
    PyInstaller.__main__.run([
        os.path.join(ROOT, 'run_installer.py'),
        '--onefile', '--console', '--clean', '--noconfirm',
        '--name', NAME,
        '--distpath', os.path.join(BUILD, 'dist'),
        '--workpath', os.path.join(BUILD, 'work'),
        '--specpath', BUILD,
        '--add-data', f'{os.path.join(ROOT, "translation")}{sep}translation',
        '--add-data', f'{os.path.join(ROOT, "fonts")}{sep}fonts',
        '--exclude-module', 'tkinter',
        '--exclude-module', 'unittest',
        '--exclude-module', 'pydoc',
    ])
    return os.path.join(BUILD, 'dist', NAME + '.exe')


def licenses() -> dict:
    """File name in the archive -> license text."""
    out = {}
    with open(os.path.join(ROOT, 'LICENSE'), encoding='utf-8') as f:
        out['zeus-and-poseidon-ru-LICENSE.txt'] = f.read()
    with open(os.path.join(ROOT, 'fonts', 'VictorMono-OFL.txt'), encoding='utf-8') as f:
        out['VictorMono-OFL.txt'] = f.read()
    dist = importlib.metadata.distribution('pillow')
    for name in ('LICENSE', 'LICENSE.txt'):
        text = dist.read_text(name) or dist.read_text(f'licenses/{name}')
        if text:
            out['Pillow-LICENSE.txt'] = text
            break
    py_license = os.path.join(sys.base_prefix, 'LICENSE.txt')
    if os.path.exists(py_license):
        with open(py_license, encoding='utf-8', errors='replace') as f:
            out['Python-LICENSE.txt'] = f.read()
    return out


def main() -> int:
    version = zpru.__version__
    exe_path = run_pyinstaller()
    os.makedirs(DIST, exist_ok=True)
    zip_path = os.path.join(DIST, f'{NAME}-{version}.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(exe_path, f'{NAME}.exe')
        # UTF-8 with BOM so that every Notepad version shows the Cyrillic correctly
        text = PLAYER_README.format(version=version).replace('\n', '\r\n')
        z.writestr('README.txt', b'\xef\xbb\xbf' + text.encode('utf-8'))
        for name, text in licenses().items():
            z.writestr(f'licenses/{name}', text)
    shutil.copy2(exe_path, os.path.join(DIST, f'{NAME}.exe'))
    print(f'\nexe: {os.path.join(DIST, NAME + ".exe")} ({os.path.getsize(exe_path) // 1024} KiB)')
    print(f'zip: {zip_path} ({os.path.getsize(zip_path) // 1024} KiB)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
