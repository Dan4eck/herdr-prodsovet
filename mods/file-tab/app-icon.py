"""Linux: copies an installed app's own PNG icon for the file tab's "Open in" menu.
argv: out path (…/mods/file-tab/app-icons/<id>.png), then the app's .desktop ids.
Finds the first .desktop file in the XDG application folders (Flatpak and Snap
exports included), reads its Icon= and looks that name up in the hicolor theme
and pixmaps. Only PNGs are copied (uninstall removes app-icons/*.png); nothing
is converted, downloaded or run. Prints one JSON line: {"icon": true|false}."""
import json
import os
import shutil
import sys
from pathlib import Path

SIZES = ('64x64', '128x128', '96x96', '256x256', '48x48', '512x512', '32x32')


def data_dirs():
    home = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    dirs = [home] + [Path(d) for d in (os.environ.get('XDG_DATA_DIRS') or '/usr/local/share:/usr/share').split(':') if d]
    dirs += [home / 'flatpak/exports/share', Path('/var/lib/flatpak/exports/share')]
    seen, out = set(), []
    for d in dirs:
        if d not in seen:
            seen.add(d)
            out.append(d)
    return out


def desktop_entry(ids):
    folders = [d / 'applications' for d in data_dirs()] + [Path('/var/lib/snapd/desktop/applications')]
    for desktop_id in ids:
        for folder in folders:
            f = folder / desktop_id
            if f.is_file():
                return f
    return None


def icon_name(entry):
    in_main = False
    for line in entry.read_text(encoding='utf-8', errors='replace').splitlines():
        line = line.strip()
        if line.startswith('['):
            in_main = line == '[Desktop Entry]'
        elif in_main and line.startswith('Icon='):
            return line[5:].strip() or None
    return None


def icon_file(name):
    if os.path.isabs(name):
        p = Path(name)
        return p if p.suffix.lower() == '.png' and p.is_file() else None
    for d in data_dirs():
        for size in SIZES:
            p = d / 'icons/hicolor' / size / 'apps' / (name + '.png')
            if p.is_file():
                return p
    for d in data_dirs():
        p = d / 'pixmaps' / (name + '.png')
        if p.is_file():
            return p
    return None


def main():
    out, ids = Path(sys.argv[1]), sys.argv[2:]
    entry = desktop_entry(ids)
    name = entry and icon_name(entry)
    src = name and icon_file(name)
    if not src:
        print(json.dumps({'icon': False}))
        return 0
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix('.tmp')
        shutil.copyfile(src, tmp)
        os.replace(tmp, out)
    print(json.dumps({'icon': True}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
