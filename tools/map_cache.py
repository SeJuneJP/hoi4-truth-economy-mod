"""Content-based cache for generated map assets; script edits do not invalidate it."""
import json
from pathlib import Path
from runtime_package import digest


def fingerprints(paths, root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(paths) if p.is_file()}


def inputs(game, root):
    assets = list((game / 'map').glob('*.bmp'))
    assets += list((game / 'map').glob('*.txt')) + list((game / 'map').glob('*.csv'))
    assets += list((game / 'map/terrain').glob('*.dds'))
    assets += list((game / 'map/strategicregions').glob('*.txt'))
    assets += list((game / 'history/states').glob('*.txt'))
    return {'game': fingerprints(assets, game), 'generator': fingerprints(
        [root / 'tools/build_antarctica_map.py', root / 'tools/map_cache.py',
         root / 'docs/antarctica-natural-earth.geojson'], root)}


def outputs(root):
    paths = [p for p in (root / 'map').rglob('*') if p.is_file()]
    paths += list((root / 'history/states').glob('*-afc_*.txt'))
    paths += list((root / 'localisation').rglob('afc_antarctica_map_*.yml'))
    paths += [root / 'docs/antarctica/map-manifest.json', root / 'docs/antarctica/implemented-map.png']
    return fingerprints(paths, root)


def valid(cache, current_inputs, root):
    return (cache.get('schema') == 1 and cache.get('inputs') == current_inputs
            and bool(cache.get('outputs')) and cache['outputs'] == outputs(root))


def build_cached(game, root, output, build, force=False):
    cache_path = output / 'docs/antarctica/build-cache.json'
    current = inputs(game, root)
    try:
        cache = json.loads(cache_path.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        cache = {}
    if not force and valid(cache, current, output):
        print('Map inputs and outputs unchanged; skipped regeneration.')
        return False
    build(game, output)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps({'schema': 1, 'inputs': current, 'outputs': outputs(output)}, indent=2) + '\n', encoding='utf-8')
    return True
