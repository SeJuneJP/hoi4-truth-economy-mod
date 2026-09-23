"""Extract a reproducible 1936 geographical baseline and emit economy profiles.

Writes only to the mod; never changes base-game history. Conditional DLC history
effects are not executed: the report explicitly identifies a static baseline.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from afc_economy_model import StateEconomy, labor_factor

ROOT = Path(__file__).resolve().parents[1]
# Verified nominal-dollar anchors; never use a gameplay screenshot as history.
TARGETS = {'USA': 84830, 'ENG': 24257.684, 'GER': 29190,
           'FRA': 15060, 'ITA': 8860, 'JAP': 5770}
# Gameplay estimates for uncalibrated regions, not claimed historical GDP.
# Rural economies must not inherit the generic industrial profile.
REGIONAL_PROFILES = {
    'CHI': (20, .35), 'PRC': (20, .35), 'GXC': (20, .35),
    'YUN': (20, .35), 'SHX': (20, .35), 'XSM': (20, .35),
    'SIK': (20, .35), 'MON': (20, .12), 'TAN': (20, .12),
    'SOV': (45, .8),
}


def parse_history(path):
    source = path.read_text(encoding='utf-8-sig')
    source = re.sub(r'"(?:\\.|[^"\\])*"|#[^\n]*',
                    lambda m: '' if m[0].startswith('#') else m[0], source)
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[{}]|>=|<=|[=<>]|[^\s{}=<>]+', source)
    pos = 0
    def block(nested=False):
        nonlocal pos
        out = []
        while pos < len(tokens) and tokens[pos] != '}':
            key = tokens[pos]; pos += 1
            if pos >= len(tokens) or tokens[pos] not in ('=', '<', '>', '<=', '>='):
                out.append((key, None)); continue
            pos += 1
            if tokens[pos] == '{':
                pos += 1; value = block(True)
            else:
                value = tokens[pos]; pos += 1
            out.append((key, value))
        if nested:
            if pos >= len(tokens): raise ValueError(f'Unclosed block: {path}')
            pos += 1
        return out
    return block()


def read_states(game, mod=ROOT):
    provinces = {}
    definition = mod / 'map/definition.csv'
    if not definition.exists(): definition = game / 'map/definition.csv'
    for line in definition.read_text(encoding='utf-8-sig').splitlines():
        fields = line.split(';')
        if len(fields) >= 8 and fields[0].isdigit():
            provinces[fields[0]] = (fields[7], fields[5] == 'true')
    files = {p.name: p for p in (game / 'history/states').glob('*.txt')}
    files.update({p.name: p for p in (mod / 'history/states').glob('*.txt')})
    rows = []
    seen = set()
    for path in sorted(files.values()):
        state = dict(parse_history(path))['state']; s = dict(state)
        history = dict(s.get('history', []))
        # Apply explicit dated blocks up to the start bookmark, not 1939 data.
        entries = list(s.get('history', []))
        for key, value in sorted(s.get('history', [])):
            if re.fullmatch(r'\d{4}\.\d+\.\d+', key) and tuple(map(int,key.split('.'))) <= (1936,1,1):
                history.update(dict(value)); entries.extend(value)
        sid = int(s['id'])
        if sid in seen: raise ValueError(f'Duplicate state ID: {sid}')
        seen.add(sid)
        owner = history.get('owner', '---')
        cores = [v for k,v in entries if k == 'add_core_of']
        ps = [provinces.get(k, ('0',False)) for k,v in s['provinces']]
        africa = Counter(c for c,_ in ps).most_common(1)[0][0] == '5'
        coastal = any(c for _,c in ps)
        b = dict(history.get('buildings', []))
        person, productivity = (22, .35) if coastal else (15, .25)
        if not africa: person, productivity = 68, 1
        if africa and owner == 'SAF': person, productivity = 50, .6
        if owner in REGIONAL_PROFILES: person, productivity = REGIONAL_PROFILES[owner]
        if owner == 'ANT': person, productivity = 15, .25
        rows.append(dict(id=sid, source=path.name, owner=owner, core=owner in cores,
                         africa=africa, coastal=coastal, population=int(s.get('manpower',0)),
                         civilians=int(b.get('industrial_complex',0)), military=int(b.get('arms_factory',0)),
                         dockyards=int(b.get('dockyard',0)), person_value=person, productivity=productivity))
    return rows


def calibrate(rows):
    result = {}
    for tag, target in TARGETS.items():
        core = [r for r in rows if r['owner']==tag and r['core']]
        pop_gdp = sum(r['population'] * r['person_value']/1e6 for r in core)
        # In low nominal-dollar economies (e.g. Japan), $68 alone exceeds GDP.
        # Keep the nonindustrial floor positive and at most 20% of the target.
        if pop_gdp > target*.2:
            person = round(target*.2*1e6/sum(r['population'] for r in core),3)
            for r in core: r['person_value'] = person
            pop_gdp = sum(r['population'] * r['person_value']/1e6 for r in core)
        effective = sum((r['civilians']+r['military'])*labor_factor(r['population'],r['civilians']+r['military']) for r in core)
        if not effective: raise ValueError(f'No industrial calibration base for {tag}')
        productivity = round((target-pop_gdp)/(460*effective),3)
        if productivity <= 0: raise ValueError(f'Invalid calibration for {tag}')
        for r in core: r['productivity'] = productivity
        actual = sum(StateEconomy(r['population'],r['civilians']+r['military'],r['person_value'],r['productivity']).local_gdp_m for r in core)
        result[tag] = dict(target_usd_m=target, modeled_usd_m=round(actual,3), productivity=productivity,
                           population=sum(r['population'] for r in core), effective_factories=round(effective*productivity,3))
    return result


def build(game, output=ROOT):
    rows = read_states(game, output)
    calibration = calibrate(rows)
    africa = [r for r in rows if r['africa']]
    summary = dict(states=len(africa), population=sum(r['population'] for r in africa),
                   civilians=sum(r['civilians'] for r in africa), military=sum(r['military'] for r in africa))
    report = dict(schema=1, units='million current 1936 US dollars',
                  scope='Static 1936 history; DLC and startup scripted changes are not executed.',
                  calibration=calibration, africa=summary, states=rows)
    dest = output / 'docs/economy'; dest.mkdir(parents=True,exist_ok=True)
    (dest/'baseline-1936.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    lines = ['# Generated by tools/build_economy_profiles.py; geographical profiles, not country buffs.',
             'afc_econ_historical_profiles = {',
             f'    set_variable = {{ global.afc_econ_us_industry_reference = {calibration["USA"]["effective_factories"]:.3f} }}']
    for r in sorted(rows,key=lambda r:r['id']):
        lines.extend([f'    {r["id"]} = {{',
                      f'        set_variable = {{ afc_econ_person_value = {r["person_value"]:.3f} }}',
                      f'        set_variable = {{ afc_econ_productivity = {r["productivity"]:.3f} }}',
                      '        set_state_flag = afc_econ_profile', '    }'])
    lines.extend(['}',''])
    path = output/'common/scripted_effects/afc_economy_profiles.txt'
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text('\n'.join(lines),encoding='utf-8')
    return dict(calibration=calibration,africa=summary)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game-dir',required=True,type=Path)
    args=p.parse_args()
    print(json.dumps(build(args.game_dir),indent=2))
