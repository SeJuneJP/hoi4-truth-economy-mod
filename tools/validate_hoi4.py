"""Launch an isolated single-mod session and collect evidence, never infer menu success."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from runtime_package import ROOT, launcher_text, inventory

ERRORS = re.compile(
    r'afc_|unknown rule|mapbuildings\.cpp|character_manager\.cpp|Invalid trigger|Unknown trigger|'
    r'Invalid effect|Unknown effect|unexpected token|MAP_ERROR|Missing State ID|'
    r'Map invalid|TOO LARGE BOX|One-pixel province|likely crash', re.I)


def read(path):
    try:
        return path.read_text(encoding='utf-8-sig', errors='replace')
    except (FileNotFoundError, PermissionError):
        return ''


def collect(userdir):
    game = read(userdir / 'logs/game.log')
    error = read(userdir / 'logs/error.log')
    setup = read(userdir / 'logs/setup.log')
    error_lines = []
    include = False
    for line in error.splitlines():
        if line.startswith('['): include = bool(ERRORS.search(line))
        elif ERRORS.search(line): include = True
        if include: error_lines.append(line)
    return {'province_lines': [s for s in game.splitlines() if 'Loaded ' in s and 'provinces' in s],
            'script_evidence': [s for s in setup.splitlines() if 'afc_' in s],
            'error_lines': error_lines,
            'error_log_bytes': len(error.encode('utf-8'))}

def validation_passed(report):
    return (report.get('isolation_verified') is True and bool(report.get('province_lines'))
            and report.get('error_lines') == [] and report.get('termination_reason') == 'exited'
            and report.get('exit_code') == 0 and report.get('main_menu') == 'verified'
            and report.get('script_parsing_complete') == 'verified' and 'failure' not in report)


def run(game, runtime, userdir, seconds):
    game, runtime, userdir = game.resolve(), runtime.resolve(), userdir.resolve()
    default = Path.home() / 'Documents/Paradox Interactive/Hearts of Iron IV'
    if userdir == default.resolve() or userdir == game or userdir == runtime:
        raise ValueError('Validation requires a separate user directory')
    existing = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq hoi4.exe', '/FO', 'CSV'],
                              capture_output=True, text=True)
    if 'hoi4.exe' in existing.stdout.lower():
        raise RuntimeError('Close the running HOI4 session before validation')
    marker = userdir / '.afc-validation'
    if userdir.exists() and any(userdir.iterdir()) and not marker.exists():
        raise ValueError('Refusing to overwrite an unmarked user directory')
    userdir.mkdir(parents=True, exist_ok=True)
    marker.write_text('Owned by validate_hoi4.py\n')
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    archive = userdir / 'runs' / stamp
    archive.mkdir(parents=True)
    if (userdir / 'logs').exists():
        shutil.move(str(userdir / 'logs'), str(archive / 'previous-logs'))
    (userdir / 'mod').mkdir(exist_ok=True)
    descriptor = read(runtime / 'descriptor.mod')
    if not descriptor:
        raise ValueError('Missing runtime descriptor')
    (userdir / 'mod/afc.mod').write_text(launcher_text(descriptor, runtime.as_posix()), encoding='utf-8')
    (userdir / 'dlc_load.json').write_text(json.dumps({'enabled_mods': ['mod/afc.mod'], 'disabled_dlcs': []}), encoding='utf-8')
    (userdir / 'settings.txt').write_text('language="l_english"\ngraphics={ size={ x=1280 y=720 } fullScreen=no borderless=no }\nmaster_volume=0\nmusic_volume=0\n', encoding='utf-8')
    normal_log = default / 'logs/system.log'
    previous_mtime = normal_log.stat().st_mtime_ns if normal_log.exists() else None
    report = {'started_utc': datetime.now(timezone.utc).isoformat(), 'userdir': str(userdir),
              'runtime': str(runtime), 'runtime_files': inventory(runtime),
              'main_menu': 'not_verified', 'script_parsing_complete': 'not_verified',
              'map_seen_seconds': None, 'isolation_verified': False,
              'termination_reason': 'interrupted', 'exit_code': None}
    started = time.perf_counter()
    # HOI4 1.19 gives launcher-settings.json gameDataPath precedence over userdir.
    # Preserve the exact bytes and restore them even on startup failure.
    settings_path = game / 'launcher-settings.json'
    original_settings = settings_path.read_bytes()
    settings = json.loads(original_settings.decode('utf-8-sig'))
    settings['gameDataPath'] = userdir.as_posix()
    (archive / 'launcher-settings.original.json').write_bytes(original_settings)
    args = [str(game / 'hoi4.exe'), '-debug']
    report['command'] = args
    proc = None
    try:
        settings_path.write_text(json.dumps(settings, indent=2), encoding='utf-8')
        proc = subprocess.Popen(args, cwd=game)
        while time.perf_counter() - started < seconds:
            elapsed = time.perf_counter() - started
            if (userdir / 'logs/system.log').exists():
                report['isolation_verified'] = True
            if normal_log.exists() and normal_log.stat().st_mtime_ns != previous_mtime:
                report['failure'] = 'Engine wrote default logs; isolated userdir was ignored'
                break
            evidence = collect(userdir)
            if evidence['province_lines'] and report['map_seen_seconds'] is None:
                report['map_seen_seconds'] = round(elapsed, 2)
                print('Map milestone:', evidence['province_lines'], flush=True)
            if proc.poll() is not None:
                report['exit_code'] = proc.returncode
                report['termination_reason'] = 'exited' if proc.returncode == 0 else 'crashed'
                break
            if elapsed > 30 and not report['isolation_verified']:
                report['failure'] = 'No isolated system.log within 30 seconds'
                break
            time.sleep(1)
        else:
            report['termination_reason'] = 'timeout'
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        settings_path.write_bytes(original_settings)
        report['elapsed_seconds'] = round(time.perf_counter() - started, 2)
        report.update(collect(userdir))
        if (userdir / 'logs').exists():
            shutil.copytree(userdir / 'logs', archive / 'logs')
        (archive / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('Report:', archive / 'report.json', flush=True)
        print(json.dumps({k: v for k, v in report.items() if k != 'runtime_files'}, ensure_ascii=False, indent=2), flush=True)
    return 0 if validation_passed(report) else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'build/runtime/Africa colonize')
    parser.add_argument('--userdir', type=Path, default=ROOT / 'build/hoi4-validation')
    parser.add_argument('--seconds', type=int, default=90)
    args = parser.parse_args()
    raise SystemExit(run(args.game_dir, args.runtime, args.userdir, args.seconds))
