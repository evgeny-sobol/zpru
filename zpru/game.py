"""Game folder access, backups, building, installing and uninstalling.

Every file the translation touches is copied to `<game>/_ru_backup/` before the
first install, and `manifest.json` there records the MD5 of the original and of
the installed version. Later installs always build from the backed-up originals,
so a new CSV version can be installed over an old one. Uninstall puts the
originals back and removes the backup folder.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import align, charmap, csvio, exe, fonts, linefiles
from .mmfile import MMFile
from .textfile import TextFile

TEXT = 'Zeus_Text.eng'
MM = 'Zeus_MM.eng'
EVENTMSG = 'Model/Zeus eventmsg.txt'
FONT_SG3 = 'DATA/Zeus_Fonts.sg3'
FONT_555 = 'DATA/Zeus_Fonts.555'
EXE = 'Zeus.exe'
BACKUP_DIR = '_ru_backup'
MANIFEST = 'manifest.json'

# MD5 of files known to work. Anything else is still processed, with a warning.
KNOWN = {
    EXE: {
        '7423a12681188325cab04f72b7dc64f1': 'GOG Zeus.exe',
        '2b63d03aea13aac3c9453e5ea08812ab': 'GOG Zeus.exe с патчем разрешения 1920x1080',
    },
    TEXT: {
        '7e3cf74cdbaaba34e5f3438c19c06158': 'оригинал GOG',
        '8cfd8e8721ab4738a1f4017d0cc98be7': 'GOG, изменён патчером разрешения',
    },
    MM: {'c1dc4d99996a5b77adb3239f48d85902': 'оригинал GOG'},
    EVENTMSG: {'8a18c3369f168e4d11210fa003aa7ed1': 'оригинал GOG'},
    FONT_SG3: {'f4c95d43340c7d8a233850ae65bc3861': 'оригинал GOG'},
    FONT_555: {'573b6c1588c3fa0b2e46250f3a953f34': 'оригинал GOG'},
}

# A text file in which fewer source strings than this share are found is not
# treated as an English original (it may already be translated).
MIN_MATCH_SHARE = 0.5


class InstallError(Exception):
    pass


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


@dataclass
class Report:
    lines: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def info(self, msg: str) -> None:
        self.lines.append(msg)
        print(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        print('ПРЕДУПРЕЖДЕНИЕ: ' + msg)

    def error(self, msg: str) -> None:
        self.errors.append(msg)
        print('ОШИБКА: ' + msg)


class Game:
    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        if not os.path.isfile(self.path(EXE)) or not os.path.isfile(self.path(TEXT)):
            raise InstallError(f'{self.root} не похожа на папку Zeus and Poseidon '
                               f'(в ней должны быть Zeus.exe и Zeus_Text.eng)')
        self.backup_root = os.path.join(self.root, BACKUP_DIR)
        self.manifest = self._load_manifest()

    def path(self, rel: str) -> str:
        return os.path.join(self.root, *rel.split('/'))

    def backup_path(self, rel: str) -> str:
        return os.path.join(self.backup_root, *rel.split('/'))

    def _load_manifest(self) -> Dict:
        p = os.path.join(self.backup_root, MANIFEST)
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                return json.load(f)
        return {'files': {}}

    def _save_manifest(self) -> None:
        os.makedirs(self.backup_root, exist_ok=True)
        with open(os.path.join(self.backup_root, MANIFEST), 'w', encoding='utf-8') as f:
            json.dump(self.manifest, f, indent=2, sort_keys=True)

    def read_current(self, rel: str) -> bytes:
        with open(self.path(rel), 'rb') as f:
            return f.read()

    def read_original(self, rel: str, adopt: bool = False) -> bytes:
        """Original (English, untranslated) content of a game file."""
        entry = self.manifest['files'].get(rel)
        cur = self.read_current(rel)
        if entry is None:
            return cur
        cur_md5 = md5(cur)
        if cur_md5 not in (entry['original_md5'], entry.get('installed_md5')):
            if adopt:
                # Forget the old backup; install() backs up the current file instead.
                del self.manifest['files'][rel]
                return cur
            raise InstallError(
                f'{rel} был изменён чем-то другим после установки русификатора. '
                f'Сначала удалите русификатор или установите его с --adopt-current, '
                f'чтобы считать текущий файл новым оригиналом.')
        with open(self.backup_path(rel), 'rb') as f:
            return f.read()

    def adventure_files(self) -> List[str]:
        out = []
        for p in sorted(glob.glob(os.path.join(self.root, 'Adventures', '*', '*.txt'))):
            out.append(os.path.relpath(p, self.root).replace('\\', '/'))
        return out

    def glyph_table(self) -> bytes:
        return exe.find_glyph_table(self.read_current(EXE))


def _known(rel: str, data: bytes) -> Optional[str]:
    return KNOWN.get(rel, {}).get(md5(data))


def _check_share(rel: str, res: align.AlignResult, rows: List[csvio.Row], rep: Report) -> None:
    total = sum(1 for r in rows if r.translation is not None)
    found = res.translated
    if total and found < total * MIN_MATCH_SHARE:
        raise InstallError(
            f'{rel}: в файле найдено только {found} из {total} переведённых строк. '
            f'Вероятно, это не английский оригинал (уже переведён или другая версия игры).')
    msg = f'{rel}: применено {found} из {total} переведённых строк'
    if res.shifted:
        msg += f' ({res.shifted} найдено на сдвинутых позициях)'
    rep.info(msg)
    if res.adapted:
        rep.info(f'  строк, отличающихся от оригинала только числами: {len(res.adapted)}; числа взяты из игры')
    if res.missing:
        rep.warn(f'{rel}: не найдено переведённых строк: {len(res.missing)}, они останутся на английском: '
                 + ', '.join(r.id for r in res.missing[:10]) + (' ...' if len(res.missing) > 10 else ''))


def build(game: Game, csv_dir: str, ttf_path: Optional[str], rep: Report,
          adopt: bool = False, unknown_fonts: bool = False) -> Dict[str, bytes]:
    """Build every translated file in memory. Returns {relative path: new content}."""
    table = game.glyph_table()
    exe_name = _known(EXE, game.read_current(EXE))
    rep.info(f'Zeus.exe: {exe_name or "неизвестная сборка"}, таблица символов в порядке')
    if not exe_name:
        rep.warn('Zeus.exe - неизвестная сборка; таблица символов подходит, но проверьте результат в игре')

    data = csvio.load_dir(csv_dir)
    out: Dict[str, bytes] = {}

    def original(rel: str) -> bytes:
        d = game.read_original(rel, adopt)
        name = _known(rel, d)
        if not name:
            rep.warn(f'{rel}: файл не совпадает ни с одним известным оригиналом (MD5 {md5(d)})')
        return d

    if 'zeus_text_ui.csv' in data:
        rows = data['zeus_text_ui.csv']
        tf = TextFile(original(TEXT))
        for g, ptr, cell in tf.repaired:
            rep.info(f'{TEXT}: указатель группы {g} ({ptr}) не указывал на начало строки; исправлен на строку {cell}')
        res = align.align(rows, tf.texts(), pos=lambda r: int(r.id),
                          same=lambda t, r: t == r.source, numbers=True)
        _check_share(TEXT, res, rows, rep)
        out[TEXT] = tf.build({i: charmap.encode_ru(t) for i, t in align.translations(res).items()})

    if 'zeus_mm_help.csv' in data:
        rows = data['zeus_mm_help.csv']
        mf = MMFile(original(MM))
        res = align.align(rows, mf.texts(), pos=lambda r: int(r.id),
                          same=lambda t, r: t == r.source, numbers=True)
        _check_share(MM, res, rows, rep)
        out[MM] = mf.build({i: charmap.encode_ru(t) for i, t in align.translations(res).items()})

    if 'zeus_eventmsg.csv' in data and os.path.exists(game.path(EVENTMSG)):
        rows = data['zeus_eventmsg.csv']
        new, res = linefiles.apply_eventmsg(original(EVENTMSG), rows)
        _check_share(EVENTMSG, res, rows, rep)
        out[EVENTMSG] = new

    if 'zeus_adventures.csv' in data:
        present = set(game.adventure_files())
        for rel, rows in sorted(linefiles.group_adventure_rows(data['zeus_adventures.csv']).items()):
            if rel not in present:
                rep.warn(f'{rel}: нет в этой папке игры, пропущен')
                continue
            d = game.read_original(rel, adopt)
            new, res, errors = linefiles.apply_adventure(d, rows)
            for e in errors:
                rep.error(e)
            _check_share(rel, res, rows, rep)
            out[rel] = new

    if ttf_path:
        sg3 = game.read_original(FONT_SG3, adopt)
        p555 = game.read_original(FONT_555, adopt)
        if not (_known(FONT_SG3, sg3) and _known(FONT_555, p555)):
            msg = ('DATA/Zeus_Fonts.* не совпадают с известными оригиналами. Цвета и размеры букв '
                   'берутся из оригинальной латиницы, поэтому из изменённых шрифтов получится неверный результат.')
            if not unknown_fonts:
                raise InstallError(msg + ' Верните оригинальные файлы или укажите --allow-unknown-fonts.')
            rep.warn(msg)
        rep.info(f'Шрифты: отрисовка букв из {os.path.basename(ttf_path)} (несколько секунд)')
        out[FONT_SG3], out[FONT_555] = fonts.build_fonts(sg3, p555, ttf_path)
        rep.info(f'{FONT_SG3}, {FONT_555}: по {len(fonts.glyph_set())} символов в каждом из {fonts.FONTS} шрифтов')

    if rep.errors:
        raise InstallError(f'ошибок: {len(rep.errors)}; ничего не записано')
    return out


def _write_atomic(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.ru_tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def install(game: Game, files: Dict[str, bytes], rep: Report) -> None:
    for rel, data in files.items():
        entry = game.manifest['files'].get(rel)
        if entry is None:
            orig = game.read_current(rel)
            os.makedirs(os.path.dirname(game.backup_path(rel)), exist_ok=True)
            shutil.copy2(game.path(rel), game.backup_path(rel))
            entry = {'original_md5': md5(orig)}
            game.manifest['files'][rel] = entry
            game._save_manifest()
        _write_atomic(game.path(rel), data)
        entry['installed_md5'] = md5(data)
        game._save_manifest()
    rep.info(f'Установлено файлов: {len(files)}. Оригиналы сохранены в {game.backup_root}')


def uninstall(game: Game, rep: Report, force: bool = False) -> None:
    files = game.manifest['files']
    if not files:
        rep.info('Удалять нечего: резервная копия не найдена.')
        return
    kept = []
    for rel, entry in sorted(files.items()):
        bak = game.backup_path(rel)
        cur_md5 = md5(game.read_current(rel)) if os.path.exists(game.path(rel)) else None
        if cur_md5 not in (entry['original_md5'], entry.get('installed_md5')) and not force:
            rep.warn(f'{rel} изменён после установки; оставлен как есть (--force вернёт оригинал всё равно)')
            kept.append(rel)
            continue
        with open(bak, 'rb') as f:
            orig = f.read()
        if md5(orig) != entry['original_md5']:
            rep.error(f'резервная копия {rel} повреждена; файл оставлен как есть')
            kept.append(rel)
            continue
        _write_atomic(game.path(rel), orig)
        shutil.copystat(bak, game.path(rel))
        rep.info(f'восстановлен {rel}')
    if kept:
        game.manifest['files'] = {k: v for k, v in files.items() if k in kept}
        game._save_manifest()
        rep.warn(f'не восстановлено файлов: {len(kept)}; их копии остаются в {game.backup_root}')
    else:
        shutil.rmtree(game.backup_root)
        rep.info('Все оригинальные файлы восстановлены, папка с резервной копией удалена.')
