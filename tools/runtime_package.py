"""Build a portable HOI4 runtime folder without development dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import time

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ('common', 'events', 'history', 'localisation', 'map', 'interface', 'gfx', 'portraits')
EXCLUDED = {'__pycache__', '.pytest_cache', '.map-deps', '.hoi4-validation'}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(root):
    paths = [root / 'descriptor.mod']
    for directory in DIRECTORIES:
        paths.extend(p for p in (root / directory).rglob('*')
                     if p.is_file() and not EXCLUDED.intersection(p.parts)
                     and p.suffix not in ('.pyc', '.pyo'))
    return {p.relative_to(root).as_posix(): {'bytes': p.stat().st_size, 'sha256': digest(p)}
            for p in sorted(paths) if p.is_file()}


def launcher_text(descriptor, path):
    text = re.sub(r'(?m)^\s*path\s*=.*\n?', '', descriptor)
    return text.rstrip() + '\npath="' + path + '"\n'


def package(source, output):
    source, output = source.resolve(), output.resolve()
    runtime = output / 'Africa colonize'
    if source == runtime or runtime in source.parents:
        raise ValueError('Output must not contain the source directory')
    if not (source / 'descriptor.mod').is_file():
        raise ValueError('Missing source descriptor.mod')
    started = time.perf_counter()
    files = inventory(source)
    # Never remove unknown files from a user-selected destination.
    if runtime.exists():
        extras = [p for p in runtime.rglob('*') if p.is_file()
                  and p.relative_to(runtime).as_posix() not in files]
        if extras:
            raise ValueError(f'Output contains stale/unknown files; choose a fresh output: {extras[0]}')
    copied = copied_bytes = 0
    for name, info in files.items():
        target = runtime / name
        if target.is_file() and target.stat().st_size == info['bytes'] and digest(target) == info['sha256']:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / name, target)
        copied += 1
        copied_bytes += info['bytes']
    actual = inventory(runtime)
    if actual != files:
        raise ValueError('Runtime verification failed')
    manifest = {'schema': 1, 'files': files, 'file_count': len(files),
                'total_bytes': sum(v['bytes'] for v in files.values())}
    (output / 'runtime-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    descriptor = (source / 'descriptor.mod').read_text(encoding='utf-8-sig')
    # Relative path works after the folder and this file are placed in userdir/mod.
    (output / 'africa_colonize.mod').write_text(
        launcher_text(descriptor, 'mod/Africa colonize'), encoding='utf-8')
    report = {'runtime': str(runtime), 'files': len(files), 'bytes': manifest['total_bytes'],
              'copied_files': copied, 'copied_bytes': copied_bytes,
              'elapsed_seconds': round(time.perf_counter() - started, 3)}
    return report


def sync_userdir(source, userdir):
    """Install the portable runtime directly into the launcher's mod folder."""
    userdir = userdir.resolve()
    moddir = userdir / 'mod'
    report = package(source, moddir)
    generated = moddir / 'africa_colonize.mod'
    legacy = moddir / 'Africa colonize.mod'
    # Preserve the launcher's existing entry name when one is already present.
    if legacy.is_file() and generated.is_file():
        legacy.write_bytes(generated.read_bytes())
        generated.unlink()
        report['launcher_mod'] = str(legacy)
    else:
        report['launcher_mod'] = str(generated)
    launcher_db = userdir / 'launcher-v2.sqlite'
    if launcher_db.is_file():
        runtime_path = str((moddir / 'Africa colonize').resolve())
        database = sqlite3.connect(launcher_db)
        try:
            columns = {row[1] for row in database.execute('pragma table_info(mods)')}
            if 'dirPath' in columns:
                database.execute(
                    "update mods set dirPath=? where lower(dirPath) like ?",
                    (runtime_path, '%africa colonize%'))
                report['launcher_cache_path'] = runtime_path
            database.commit()
        finally:
            database.close()
    report['userdir'] = str(userdir)
    return report


def inspect_paths(userdir, runtime):
    expected = inventory(runtime)
    reports = []
    for descriptor in sorted((userdir / 'mod').glob('*.mod')):
        text = descriptor.read_text(encoding='utf-8-sig', errors='replace')
        match = re.search(r'(?m)^\s*path\s*=\s*"([^"]+)"', text)
        if not match:
            continue
        path = Path(match[1])
        if not path.is_absolute():
            path = userdir / path
        path = path.resolve()
        if 'africa' not in str(path).lower() and 'afc_' not in text and '殖民地拓展' not in text:
            continue
        files = inventory(path) if path.is_dir() else {}
        changed = sorted(k for k in expected.keys() | files.keys() if expected.get(k) != files.get(k))
        reports.append({'descriptor': str(descriptor), 'resolved_path': str(path),
                        'exists': path.is_dir(), 'matches_runtime': files == expected,
                        'different_files': changed,
                        'development_directory': (path / 'tools').exists()})
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/runtime')
    parser.add_argument('--inspect-userdir', type=Path)
    parser.add_argument('--sync-userdir', type=Path,
                        help='Install the current source directly into a HOI4 user directory')
    args = parser.parse_args()
    if args.inspect_userdir:
        result = inspect_paths(args.inspect_userdir, args.output / 'Africa colonize')
    elif args.sync_userdir:
        result = sync_userdir(args.source, args.sync_userdir)
    else:
        result = package(args.source, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
