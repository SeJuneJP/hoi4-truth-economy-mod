import importlib.util
import json
import sqlite3
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from runtime_package import package, inventory, inspect_paths, sync_userdir
from map_cache import build_cached


class RuntimeTools(unittest.TestCase):
    def test_runtime_includes_random_portrait_pools(self):
        portraits=self.source/'portraits'
        portraits.mkdir()
        (portraits/'test.txt').write_text('continent = { name = antarctica }')
        out=self.root/'out'
        package(self.source,out)
        self.assertEqual((out/'Africa colonize/portraits/test.txt').read_text(),
                         'continent = { name = antarctica }')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        (self.source / 'descriptor.mod').write_text('name="test"\n', encoding='utf-8')
        (self.source / 'map').mkdir()
        (self.source / 'map/provinces.bmp').write_bytes(b'map')

    def test_package_is_portable_filtered_and_incremental(self):
        (self.source / 'tools').mkdir()
        (self.source / 'tools/dependency.py').write_text('excluded')
        out = self.root / 'user/mod'
        first = package(self.source, out)
        manifest = (out / 'runtime-manifest.json').read_bytes()
        target = out / 'Africa colonize/map/provinces.bmp'
        stamp = target.stat().st_mtime_ns
        second = package(self.source, out)
        self.assertEqual(first['files'], 2)
        self.assertEqual(second['copied_bytes'], 0)
        self.assertEqual(stamp, target.stat().st_mtime_ns)
        self.assertEqual(manifest, (out / 'runtime-manifest.json').read_bytes())
        self.assertFalse((out / 'Africa colonize/tools').exists())
        reports = inspect_paths(self.root / 'user', out / 'Africa colonize')
        self.assertEqual(len(reports), 1)
        self.assertTrue(reports[0]['matches_runtime'])
        target.write_bytes(b'bad')
        self.assertEqual(package(self.source, out)['copied_files'], 1)

    def test_unknown_destination_files_are_not_deleted(self):
        out = self.root / 'out'
        package(self.source, out)
        extra = out / 'Africa colonize/private.txt'
        extra.write_text('keep')
        with self.assertRaises(ValueError):
            package(self.source, out)
        self.assertEqual(extra.read_text(), 'keep')

    def test_sync_userdir_installs_relative_launcher_descriptor(self):
        userdir = self.root / 'hoi4'
        (userdir / 'mod').mkdir(parents=True)
        (userdir / 'mod/Africa colonize.mod').write_text('path="C:/stale"\n', encoding='utf-8')
        report = sync_userdir(self.source, userdir)
        installed = userdir / 'mod'
        runtime = installed / 'Africa colonize'
        descriptor = (installed / 'Africa colonize.mod').read_text()
        self.assertEqual(report['userdir'], str(userdir.resolve()))
        self.assertTrue(runtime.is_dir())
        self.assertIn('path="mod/Africa colonize"', descriptor)
        self.assertFalse((installed / 'africa_colonize.mod').exists())
        self.assertTrue((runtime / 'map/provinces.bmp').is_file())
        self.assertTrue(inspect_paths(userdir, runtime)[0]['matches_runtime'])

    def test_sync_userdir_updates_launcher_cached_path(self):
        userdir = self.root / 'hoi4'
        (userdir / 'mod').mkdir(parents=True)
        db = sqlite3.connect(userdir / 'launcher-v2.sqlite')
        db.execute('create table mods (id text primary key, dirPath text)')
        db.execute('insert into mods values (?, ?)', ('mod-id', r'D:\Africa colonize'))
        db.commit()
        db.close()
        report = sync_userdir(self.source, userdir)
        db = sqlite3.connect(userdir / 'launcher-v2.sqlite')
        path = db.execute('select dirPath from mods where id=?', ('mod-id',)).fetchone()[0]
        db.close()
        self.assertEqual(path, str((userdir / 'mod/Africa colonize').resolve()))
        self.assertIn('launcher_cache_path', report)

    def test_map_cache_tracks_inputs_outputs_but_not_gameplay(self):
        game = self.root / 'game'
        (game / 'map').mkdir(parents=True)
        baseline = game / 'map/provinces.bmp'
        baseline.write_bytes(b'base')
        calls = []
        def build(game, output):
            calls.append(1)
            (output / 'map/provinces.bmp').write_bytes(b'generated')
        self.assertTrue(build_cached(game, self.source, self.source, build))
        self.assertFalse(build_cached(game, self.source, self.source, build))
        (self.source / 'events').mkdir()
        (self.source / 'events/event.txt').write_text('changed')
        self.assertFalse(build_cached(game, self.source, self.source, build))
        baseline.write_bytes(b'new baseline')
        self.assertTrue(build_cached(game, self.source, self.source, build))
        (self.source / 'map/provinces.bmp').unlink()
        self.assertTrue(build_cached(game, self.source, self.source, build))
        self.assertTrue(build_cached(game, self.source, self.source, build, force=True))
        self.assertEqual(len(calls), 4)

    def test_hoi4_validation_collects_economy_script_errors(self):
        from validate_hoi4 import ERRORS
        self.assertTrue(ERRORS.search('afc_econ invalid effect'))
        self.assertTrue(ERRORS.search('Unknown trigger'))


if __name__ == '__main__':
    unittest.main()
