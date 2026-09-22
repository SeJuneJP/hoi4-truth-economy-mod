"""Rebuild only Canada-owned files from the archived user draft and reviewed rules.

Run explicitly after editing this source. Native canada.txt is copied only when
absent, so rebuilding never overwrites later edits to the integrated vanilla tree.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('D:/SteamLibrary/steamapps/common/Hearts of Iron IV')
DATA = json.loads((ROOT / 'docs/canada/user-draft-2026-09-20.json').read_text(encoding='utf-8-sig'))
LOC = {}


def write(path, text, bom=False):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + '\n', encoding='utf-8-sig' if bom else 'utf-8')


def loc(key, text):
    LOC[key] = text.strip().replace('"', '”').replace('\r', '').replace('\n', r'\n')
    return key


def fid(nid):
    return 'afc_can_' + nid.lower()


AI_BRANCH = [fid(node['id']) for node in DATA['nodes']]
AI_HISTORICAL_BRANCH = [
    fid(nid) for nid in (
        'A01', 'A02', 'A03', 'A04', 'B01', 'B02', 'B03', 'B04',
        'C01', 'C02', 'C03', 'C04', 'D01', 'D02', 'D03', 'D04',
        'F02', 'F01', 'F03', 'F04', 'E01', 'E02', 'E03', 'E04',
    )
]


def block(name, body):
    return name + ' = {\n' + '\n'.join('\t' + line for line in body.splitlines()) + '\n}\n'


def _focus_line(line):
    """Return a bare focus name while retaining native comments verbatim."""
    stripped = line.strip()
    if not stripped or stripped.startswith('#'):
        return None
    name = stripped.split('#', 1)[0].strip()
    return name if name and all(char.isalnum() or char == '_' for char in name) else None


def _inject_ai_branch(source, branch):
    """Insert AFC focuses into every vanilla ai_national_focuses list."""
    marker = 'ai_national_focuses'
    cursor = 0
    output = []
    while True:
        start = source.find(marker, cursor)
        if start < 0:
            output.append(source[cursor:])
            break
        open_brace = source.find('{', start)
        if open_brace < 0:
            output.append(source[cursor:])
            break
        depth = 0
        close_brace = None
        for pos in range(open_brace, len(source)):
            if source[pos] == '{':
                depth += 1
            elif source[pos] == '}':
                depth -= 1
                if depth == 0:
                    close_brace = pos
                    break
        if close_brace is None:
            raise ValueError('Unclosed ai_national_focuses block')
        body = source[open_brace + 1:close_brace]
        lines = body.splitlines()
        native_count = sum(_focus_line(line) is not None for line in lines)
        interval = max(1, native_count // (len(branch) + 1))
        additions = iter(branch)
        inserted = 0
        rebuilt = []
        for line in lines:
            rebuilt.append(line)
            if _focus_line(line) is not None and inserted < len(branch):
                native_seen = sum(_focus_line(item) is not None for item in rebuilt)
                if native_seen % interval == 0:
                    focus = branch[inserted]
                    rebuilt.extend((f'\t\t# AFC Canada sovereignty branch', f'\t\t{focus}'))
                    inserted += 1
        while inserted < len(branch):
            rebuilt.extend(('\t\t# AFC Canada sovereignty branch', f'\t\t{branch[inserted]}'))
            inserted += 1
        output.append(source[cursor:open_brace + 1])
        output.append('\n'.join(rebuilt))
        output.append(source[close_brace:close_brace + 1])
        cursor = close_brace + 1
    return ''.join(output)


def write_ai_plans():
    """Copy vanilla Canada plans and interleave the generated branch."""
    historical = (GAME / 'common/ai_strategy_plans/CAN_historical_strategy_plan.txt').read_text(encoding='utf-8-sig')
    alternate = (GAME / 'common/ai_strategy_plans/CAN_alternate_strategy_plan.txt').read_text(encoding='utf-8-sig')
    write('common/ai_strategy_plans/CAN_historical_strategy_plan.txt',
          _inject_ai_branch(historical, AI_HISTORICAL_BRANCH))
    write('common/ai_strategy_plans/CAN_alternate_strategy_plan.txt',
          _inject_ai_branch(alternate, AI_BRANCH))


SUBJECT = 'is_subject_of = ENG\nENG = { exists = yes }'
NONHOSTILE_USA = 'USA = { exists = yes is_subject = no NOT = { has_war_with = CAN } NOT = { has_war_with = ENG } }'
SAFE_USA = NONHOSTILE_USA + '\nNOT = { any_country = { is_in_faction_with = USA has_war_with = CAN } }'
SAFE_ENG = 'ENG = { exists = yes NOT = { has_war_with = CAN } }\nNOT = { any_country = { is_in_faction_with = ENG has_war_with = CAN } }'


def land(building, n, coastal=False):
    return ('is_owned_by = CAN\nis_controlled_by = CAN\nis_core_of = CAN\nis_on_continent = north_america\n'
            + ('is_coastal = yes\n' if coastal else '')
            + f'free_building_slots = {{ building = {building} size > {n-1} include_locked = yes }}')


BUILD = {'D01': ('arms_factory', 2, False), 'D02': ('arms_factory', 2, False),
         'D03': ('dockyard', 2, True), 'D04': ('arms_factory', 1, False), 'F04': ('industrial_complex', 4, False)}
conditions = {n['id']: SUBJECT for n in DATA['nodes'] if n['id'][0] in 'ABC'}
conditions.update({
    'A02': 'OR = { is_subject = no is_subject_of = ENG }',
    'A03': 'OR = { is_subject = no is_subject_of = ENG }',
    'A04': 'OR = { is_subject = no is_subject_of = ENG }',
    'B01': 'OR = { is_subject = no is_subject_of = ENG }\nENG = { exists = yes }\nNOT = { has_war_with = ENG }\ndate > 1937.4.30',
    'B02': 'OR = { is_subject = no is_subject_of = ENG }\nNOT = { has_war_with = ENG }',
    'B03': SUBJECT + '\nENG = { has_war_with = GER }',
    'B04': SUBJECT + '\nENG = { has_war_with = GER }',
    'C02': SUBJECT + '\nNOT = { has_country_flag = afc_transition_active }',
    'C03': SUBJECT + '\nNOT = { has_country_flag = afc_transition_active }',
    'D01': '',
    'D02': 'date > 1939.11.30\nENG = { exists = yes }\nNOT = { has_war_with = ENG }\nOR = { is_in_faction_with = ENG any_enemy_country = { has_war_with = ENG } }',
    'D03': 'has_war = yes',
    'D04': 'date > 1940.3.31\nhas_war = yes',
    'E01': NONHOSTILE_USA,
    'E02': NONHOSTILE_USA + '\ndate > 1940.7.31\nhas_war_with = GER',
    'E03': NONHOSTILE_USA,
    'E04': SAFE_USA + '\nOR = { is_subject = no is_subject_of = ENG }\nNOT = { is_faction_leader = yes }',
    'F01': SUBJECT + '\nENG = { has_war_with = GER }\nNOT = { is_in_faction_with = GER }',
    'F02': SUBJECT + '\n' + SAFE_ENG + '\ncheck_variable = { afc_can_p > 3 }\nNOT = { has_country_flag = afc_transition_active }\nNOT = { has_country_flag = afc_transition_used }\nNOT = { has_dynamic_modifier = { modifier = afc_subject_exploitation_penalty } }\nNOT = { has_completed_focus = afc_can_e01 }',
    'F03': 'is_subject = no',
    'F04': 'is_subject = no',
})
for nid, (building, n, coastal) in BUILD.items():
    conditions[nid] += '\n' + block('any_owned_state', land(building, n, coastal))

PP = {'A01': 150, 'A03': 150, 'A04': 25, 'B01': 25, 'B03': 50, 'E01': 50, 'E03': 100, 'E04': 50, 'F03': 150, 'F04': 125}
STAB = {'A02', 'B02', 'C04', 'E02', 'F03'}
POS = {'A01': (40, 0), 'A02': (40, 1), 'A03': (40, 2), 'A04': (40, 3),
       'B01': (34, 2), 'B02': (34, 3), 'B03': (34, 4), 'B04': (34, 5),
       'C01': (46, 2), 'C02': (45, 3), 'C03': (47, 3), 'C04': (46, 4),
       'D01': (28, 2), 'D02': (27, 3), 'D03': (29, 3), 'D04': (28, 4),
       'E01': (52, 3), 'E02': (52, 4), 'E03': (52, 5), 'E04': (52, 6),
       'F01': (38, 6), 'F02': (42, 6), 'F03': (40, 7), 'F04': (40, 8)}
ICONS = {
    'A01': 'GFX_focus_generic_diplomatic_treaty',
    'A02': 'GFX_focus_generic_self_management',
    'A03': 'GFX_goal_generic_political_pressure',
    'A04': 'GFX_goal_generic_neutrality_focus',
    'B01': 'GFX_goal_generic_major_alliance',
    'B02': 'GFX_focus_generic_concessions',
    'B03': 'GFX_goal_generic_propaganda',
    'B04': 'GFX_goal_generic_national_unity',
    'C01': 'GFX_goal_generic_trade',
    'C02': 'GFX_goal_generic_construct_civ_factory',
    'C03': 'GFX_goal_generic_military_deal',
    'C04': 'GFX_focus_generic_treaty',
    'D01': 'GFX_goal_generic_construction',
    'D02': 'GFX_goal_generic_air_doctrine',
    'D03': 'GFX_goal_generic_navy_anti_submarine',
    'D04': 'GFX_goal_generic_production2',
    'E01': 'GFX_goal_generic_positive_trade_relations',
    'E02': 'GFX_focus_generic_home_defense',
    'E03': 'GFX_focus_generic_military_mission',
    'E04': 'GFX_goal_generic_alliance',
    'F01': 'GFX_goal_generic_territory_or_war',
    'F02': 'GFX_focus_generic_diplomatic_treaty',
    'F03': 'GFX_goal_generic_scientific_exchange',
    'F04': 'GFX_goal_generic_construction2',
}
focuses, events = [], ['add_namespace = afc_can']


def notify(event_id, extra=''):
    return f'if = {{ limit = {{ ENG = {{ exists = yes }} {extra} }} ENG = {{ country_event = {{ id = afc_can.{event_id} days = 1 }} }} }}'


def event(eid, title, desc, options, extra=''):
    prefix = f'afc_can.{eid}'
    loc(prefix + '.t', title)
    loc(prefix + '.d', desc)
    picture = 'GFX_report_event_generic_parliament' if eid in (7, 100, 102) else 'GFX_report_event_generic_sign_treaty1'
    body = f'id = {prefix}\ntitle = {prefix}.t\ndesc = {prefix}.d\npicture = {picture}\nis_triggered_only = yes\n' + extra
    for i, (name, effect) in enumerate(options):
        k = loc(prefix + '.' + chr(97 + i), name)
        body += block('option', f'name = {k}\n{effect}')
    events.append(block('country_event', body))


for idx, node in enumerate(DATA['nodes'], 1):
    nid = node['id']
    key = fid(nid)
    loc(key, node['name'])
    loc(key + '_desc', node['description'])
    x, y = POS[nid]
    x += 30  # Native tree reaches x=44; keep the new branch beyond its edge.
    body = f'id = {key}\nicon = {ICONS[nid]}\nx = {x}\ny = {y}\ncost = {node["days"]/7:.9f}\n'
    if node['mode'] == 'any' and node['parents']:
        body += block('prerequisite', '\n'.join('focus = ' + fid(p) for p in node['parents']))
    else:
        for p in node['parents']:
            body += block('prerequisite', 'focus = ' + fid(p))
    if node['exclusive']:
        body += block('mutually_exclusive', 'focus = ' + fid(node['exclusive']))
    body += block('available', 'tag = CAN\n' + conditions[nid])
    if nid in ('A01', 'B04', 'C01', 'C02', 'C03', 'C04', 'F01'):
        body += 'bypass = { is_subject = no }\n'
    if nid == 'B03':
        body += 'bypass = { OR = { is_subject = no has_war_with = GER } }\n'
    if nid == 'F02':
        body += 'bypass = { OR = { is_subject = no has_country_flag = afc_can_transition } }\n'
    body += 'cancelable = ' + ('no' if not node['canPause'] or not node['canCancel'] else 'yes') + '\n'
    # Whole available block pauses for industry; diplomacy failures cancel.
    body += 'cancel_if_invalid = ' + ('no' if nid in ('D01', 'D03', 'D04') else 'yes') + '\ncontinue_if_invalid = no\navailable_if_capitulated = no\n'
    body += 'ai_will_do = { factor = 8 modifier = { factor = 1.5 has_war = no } modifier = { factor = 2 has_country_flag = afc_can_sovereignty_started } }\n'
    reward = []
    if nid[0] in 'ABC':
        points = 2 if nid in ('C02', 'C03') else 1
        reward += [f'if = {{ limit = {{ is_subject_of = ENG }} custom_effect_tooltip = afc_can_progress_{points}_tt hidden_effect = {{ add_to_variable = {{ afc_can_p = {points} }} afc_can_progress_changed = yes }} }}']
    if nid in PP:
        reward += [f'add_political_power = {PP[nid]}']
    if nid in STAB:
        reward += ['add_stability = 0.10']
    if nid == 'A01':
        reward += ['set_country_flag = afc_can_sovereignty_started']
    if nid == 'B04':
        reward += ['add_war_support = 0.10']
    if nid in ('C02', 'C03'):
        building = 'industrial_complex' if nid == 'C02' else 'arms_factory'
        reward += [f'ENG = {{ add_offsite_building = {{ type = {building} level = 2 }} }}']
    if nid in BUILD:
        building, n, coastal = BUILD[nid]
        reward += [block('random_owned_state', block('limit', land(building, n, coastal)) + f'add_extra_state_shared_building_slots = {n}\nadd_building_construction = {{ type = {building} level = {n} instant_build = yes }}')]
    reward += {'D02': ['air_experience = 25'], 'D03': ['navy_experience = 15'], 'D04': ['army_experience = 15'],
               'E01': ['diplomatic_relation = { country = USA relation = non_aggression_pact active = yes }'],
               'E02': ['USA = { give_guarantee = CAN }'], 'E03': ['army_experience = 25', 'air_experience = 25'],
               'E04': ['afc_can_north_america = yes'], 'F01': ['country_event = { id = afc_can.100 }'],
               'F02': ['set_country_flag = afc_can_treaty_pending', 'ENG = { country_event = { id = afc_can.200 days = 1 } }']}.get(nid, [])
    if node['eventBody'].strip() != '无' and nid not in ('F01', 'F02'):
        reward.append(notify(idx, 'any_enemy_country = { has_war_with = ENG }' if nid in ('D03', 'D04') else ''))
        # Expand instruction-like placeholders into actual British event prose.
        prose = {
            'C02': '加拿大向我国提供了两座民用工厂的工业援助。作为交换，渥太华要求降低过渡期间的工业贡献和人力负担，并尽早落实独立安排。这份援助为双方进一步达成协议创造了条件。',
            'C03': '加拿大为我国提供了两座军用工厂的军需生产能力。渥太华希望以这份援助换取更宽松的独立条件；我们也将因此减少维持过渡安排所需的行政投入。',
            'D02': '加拿大扩充了航空训练和相关军需生产体系，新增2座军用工厂并积累空军经验。即使渥太华已经取得独立，只要双方继续合作，这项训练安排仍可服务于共同防务。',
            'D03': '面对共同的敌人，加拿大扩建了2座海军船坞并积累护航经验。渥太华的造舰和护航投入将加强横跨大西洋的海上补给线。',
            'D04': '加拿大开始集中协调本国的战争生产，新增1座军用工厂并积累陆军经验。在这场共同战争中，渥太华将以更自主的方式组织军需供应。',
            'E03': '加拿大与美国的常设联合防御委员会开始持续开展防务协调。渥太华正在把北美合作从临时接触转为日常工作，积累陆军与空军经验，并进一步强化自身的决策能力。',
            'E04': '加拿大和美国的联系愈加紧密。渥太华公开反对英国继续干预本国事务，宣布解除附属关系并加入美国所在阵营。若美国此前领导的是原有的美联邦，这一阵营现将以北美联邦之名继续运作。',
        }.get(nid, node['eventBody'])
        event(idx, node['eventTitle'], prose, [(node['eventOptions'], '')])
    body += block('completion_reward', '\n'.join(reward))
    focuses.append(block('shared_focus', body))

write('common/national_focus/afc_canada_shared.txt', '# User draft mapping: docs/canada/implementation-plan.md\n\n' + '\n'.join(focuses))
vanilla_target = ROOT / 'common/national_focus/canada.txt'
if not vanilla_target.exists():
    native = (GAME / 'common/national_focus/canada.txt').read_text(encoding='utf-8-sig')
    end = native.rfind('}')
    native = native[:end] + '\n\t# AFC: append Canada sovereignty branch; native focuses preserved.\n\tshared_focus = afc_can_a01\n' + native[end:]
    write('common/national_focus/canada.txt', native)
write('common/national_focus/afc_canada_fallback.txt', '''focus_tree = {
 id = afc_canada_without_tfv
 country = { factor = 0 modifier = { add = 20 tag = CAN NOT = { has_dlc = "Together for Victory" } } }
 default = no
 shared_focus = afc_can_a01
}''')
write_ai_plans()

# Linear tier data is easy to audit against the agreed table.
terms = 'clamp_variable = { var = afc_can_p min = 0 max = 6 }\n'
tiers = [(360,150,1,0,200),(300,120,.85,-.1,175),(240,90,.7,-.2,150),(180,60,.55,-.3,120),(120,30,.4,-.4,90),(90,0,.25,-.45,60),(60,0,.1,-.5,30)]
for p, (days, manpower, admin, share, pp) in enumerate(tiers):
    assignments = {'days': days, 'manpower_rate': manpower, 'admin': admin, 'share_adjustment': share}
    terms += block('if', f'limit = {{ check_variable = {{ afc_can_p = {p} }} }}\n' + '\n'.join(f'set_variable = {{ afc_can_{k} = {v} }}' for k, v in assignments.items()))
effects = block('afc_can_set_terms', terms)
effects += '''
# CAN scope. P gains during a running protocol only reduce future obligations.
afc_can_progress_changed = {
 afc_can_set_terms = yes
 if = {
  limit = { has_country_flag = afc_can_transition is_subject_of = ENG has_autonomy_state = afc_autonomy_transition }
  if = {
   limit = { check_variable = { afc_can_remaining > afc_can_days } }
   set_variable = { afc_can_remaining = afc_can_days }
  }
  add_dynamic_modifier = { modifier = afc_can_transition_adjustment }
  force_update_dynamic_modifier = yes
  ENG = { afc_refresh_administration_cost = yes }
 }
}

# ENG decision scope, FROM = CAN. Costs are paid by the decision, once.
afc_can_begin_transition = {
 FROM = {
  afc_can_set_terms = yes
  set_country_flag = afc_transition_active
  set_country_flag = afc_transition_used
  set_country_flag = afc_can_transition
  clr_country_flag = afc_can_treaty_pending
  set_variable = { afc_transition_overlord = ROOT }
  set_variable = { afc_can_remaining = afc_can_days }
 }
 set_autonomy = { target = FROM autonomy_state = afc_autonomy_transition freedom_level = 0.5 end_wars = no end_civil_wars = no }
 FROM = {
  add_dynamic_modifier = { modifier = afc_can_transition_adjustment }
  set_variable = { afc_transition_manpower = manpower_k }
  multiply_variable = { afc_transition_manpower = afc_can_manpower_rate }
  round_variable = afc_transition_manpower
  ROOT = { add_manpower = FROM.afc_transition_manpower }
  multiply_variable = { afc_transition_manpower = -1 }
  add_manpower = afc_transition_manpower
 }
 afc_refresh_administration_cost = yes
}

# CAN scope. Never release Canada from a third-party overlord.
afc_can_become_independent = {
 if = {
  limit = { is_subject_of = ENG }
  ENG = { set_autonomy = { target = CAN autonomy_state = autonomy_free end_wars = no end_civil_wars = no } }
  afc_grant_independence_reconstruction = yes
  afc_can_on_free = yes
 }
}

afc_can_cleanup = {
 clr_country_flag = afc_can_transition
 clr_country_flag = afc_transition_active
 clr_country_flag = afc_can_daily_autonomy
 clr_country_flag = afc_can_treaty_pending
 set_variable = { afc_can_remaining = 0 }
 remove_dynamic_modifier = { modifier = afc_can_transition_adjustment }
 ENG = { afc_refresh_administration_cost = yes }
}

# CAN scope, invoked from on_subject_free. Hostile rejection resolves only now.
afc_can_on_free = {
 if = {
  limit = { has_country_flag = afc_can_rejected }
  clr_country_flag = afc_can_rejected
  if = {
   limit = { ENG = { exists = yes } }
   if = { limit = { is_in_faction_with = ENG } faction_leader = { remove_from_faction = CAN } }
   ENG = { country_event = { id = afc_can.203 days = 1 } }
  }
 }
 else_if = {
  limit = { OR = { has_country_flag = afc_can_transition has_country_flag = afc_can_daily_autonomy } }
  if = { limit = { ENG = { exists = yes } } ENG = { country_event = { id = afc_can.204 days = 1 } } }
 }
 afc_can_cleanup = yes
}

afc_can_reject_treaty = {
 clr_country_flag = afc_can_treaty_pending
 set_country_flag = afc_can_rejected
 set_country_flag = afc_can_daily_autonomy
 add_autonomy_score = { value = 500 localization = afc_can_rejection_autonomy }
}

afc_can_daily_growth = {
 add_autonomy_score = { value = 5 localization = afc_can_daily_autonomy_tt }
 if = {
  limit = { compare_autonomy_progress_ratio > 0.999 }
  afc_can_advance_autonomy = yes
 }
}

afc_can_daily = {
 if = {
  limit = { tag = CAN }
  if = {
   limit = { NOT = { is_subject_of = ENG } }
   if = {
    limit = { is_subject = no }
    if = {
     limit = { OR = { has_country_flag = afc_can_rejected has_country_flag = afc_can_transition has_country_flag = afc_can_daily_autonomy } }
     afc_can_on_free = yes
    }
   }
   else = {
    if = {
     limit = { OR = { has_country_flag = afc_can_rejected has_country_flag = afc_can_transition has_country_flag = afc_can_daily_autonomy } }
     afc_can_on_free = yes
    }
   }
  }
  else = {
   if = {
    limit = { has_country_flag = afc_can_transition }
    if = {
     limit = { has_autonomy_state = afc_autonomy_transition is_subject_of = var:afc_transition_overlord }
     subtract_from_variable = { afc_can_remaining = 1 }
     if = { limit = { check_variable = { afc_can_remaining < 1 } } afc_can_become_independent = yes }
    }
    else = { afc_can_cleanup = yes }
   }
   if = { limit = { is_subject_of = ENG has_country_flag = afc_can_daily_autonomy } afc_can_daily_growth = yes }
  }
 }
}

afc_can_join_britain = {
 if = {
  limit = { NOT = { is_in_faction_with = ENG } }
  if = { limit = { is_in_faction = yes } faction_leader = { remove_from_faction = CAN } }
  ENG = {
   if = { limit = { is_in_faction = no } create_faction = afc_can_commonwealth_allies }
   faction_leader = { add_to_faction = CAN }
  }
 }
}

afc_can_north_america = {
 afc_can_become_independent = yes
 afc_can_cleanup = yes
 set_country_flag = afc_can_north_american_path
 if = {
  limit = { NOT = { is_in_faction_with = USA } }
  if = { limit = { is_in_faction = yes } faction_leader = { remove_from_faction = CAN } }
 }
 USA = {
  if = { limit = { is_in_faction = no } create_faction = afc_can_north_american_federation }
  else_if = {
   limit = { has_faction_template = faction_template_usa_commonwealth }
   faction_leader = { set_faction_name = afc_can_north_american_federation }
  }
  faction_leader = { add_to_faction = CAN }
 }
}
'''
# Follow the supported native tier ladder; one promotion per day, no cascading.
chain = [('autonomy_collaboration_government','autonomy_integrated_puppet'), ('autonomy_integrated_puppet','autonomy_puppet'),
         ('autonomy_puppet','autonomy_colony'), ('autonomy_colony','autonomy_dominion'),
         ('autonomy_dominion','autonomy_free'), ('autonomy_associated_dominion','autonomy_free'),
         ('autonomy_reichskommissariat','autonomy_reichsprotectorate'), ('autonomy_reichsprotectorate','autonomy_satellite'),
         ('autonomy_satellite','autonomy_free'), ('autonomy_wtt_imperial_protectorate','autonomy_wtt_imperial_associate'),
         ('autonomy_wtt_imperial_associate','autonomy_wtt_imperial_subject'), ('autonomy_wtt_imperial_subject','autonomy_free'),
         ('autonomy_supervised_state','autonomy_free'), ('autonomy_personal_union','autonomy_free')]
advance = ''
for i, (before, after) in enumerate(chain):
    effect = 'afc_can_become_independent = yes' if after == 'autonomy_free' else f'ENG = {{ set_autonomy = {{ target = CAN autonomy_state = {after} freedom_level = 0 end_wars = no end_civil_wars = no }} }}'
    advance += block('if' if i == 0 else 'else_if', f'limit = {{ has_autonomy_state = {before} }}\n{effect}')
effects += block('afc_can_advance_autonomy', advance)
write('common/scripted_effects/afc_canada_effects.txt', effects)

event(100, '加拿大决定战争与和平', '英德战争已经爆发。议会必须决定：以独立国家身份参战，还是暂缓参战并持续推进自治。', [
    ('以自己的名义参战', '''ai_chance = { factor = 90 }
trigger = { is_subject_of = ENG ENG = { has_war_with = GER } NOT = { is_in_faction_with = GER } }
if = {
 limit = { is_subject_of = ENG ENG = { has_war_with = GER } NOT = { is_in_faction_with = GER } }
afc_can_become_independent = yes
if = { limit = { NOT = { has_war_with = GER } } add_to_war = { targeted_alliance = ENG enemy = GER hostility_reason = asked_to_join single_target_only = yes } }
ENG = { country_event = { id = afc_can.101 days = 1 } }
}'''),
    ('暂缓参战，继续推进自治', '''ai_chance = { factor = 10 }
trigger = { is_subject_of = ENG ENG = { has_war_with = GER } NOT = { is_in_faction_with = GER } NOT = { has_war_with = GER } }
if = {
 limit = { is_subject_of = ENG ENG = { has_war_with = GER } NOT = { is_in_faction_with = GER } NOT = { has_war_with = GER } }
set_country_flag = afc_can_daily_autonomy
custom_effect_tooltip = afc_can_daily_autonomy_tt
ENG = { country_event = { id = afc_can.102 days = 1 } }
}'''),
    ('局势已改变', 'trigger = { OR = { NOT = { is_subject_of = ENG } ENG = { NOT = { has_war_with = GER } } is_in_faction_with = GER } }')])
event(101, '加拿大宣布参战', '加拿大以自己的名义决定参加对德战争，并结束与我国的附属关系。渥太华将作为自主国家与我们并肩作战。', [('暴雨过后再谈生活', '')])
event(102, '加拿大宣布不参战', '加拿大决定暂缓参加对德战争。附属关系暂时保留，但其自治运动将持续发展，每日增加5自治度，直至独立。', [('他们做出了错误的选择', '')])
valid_treaty = '''has_country_flag = afc_can_treaty_pending
is_subject_of = ENG
NOT = { has_country_flag = afc_transition_active }
NOT = { has_country_flag = afc_transition_used }
NOT = { has_completed_focus = afc_can_e01 }
NOT = { has_dynamic_modifier = { modifier = afc_subject_exploitation_penalty } }
'''
event(200, '加拿大希望现在独立', '加拿大希望独立，并且表示独立后可以给我们一些经济好处。如果我们拒绝，加拿大仍会保留附属地位，但自治诉求将显著上升，最终可能与我们决裂。', [
    ('天要下雨，随他去吧', '''ai_chance = { factor = 75 modifier = { factor = 2 CAN = { check_variable = { afc_can_p > 4 } } } modifier = { factor = 2 CAN = { check_variable = { afc_can_p > 5 } } } }
trigger = { CAN = { ''' + valid_treaty + SAFE_ENG + ''' } }
if = {
 limit = { CAN = { ''' + valid_treaty + SAFE_ENG + ''' } }
CAN = { clr_country_flag = afc_can_treaty_pending afc_can_become_independent = yes afc_can_join_britain = yes }
add_dynamic_modifier = { modifier = afc_can_trade_settlement days = 180 }
}'''),
    ('没门！', '''ai_chance = { factor = 25 }
trigger = { CAN = { ''' + valid_treaty + ''' } }
if = {
 limit = { CAN = { ''' + valid_treaty + ''' } }
CAN = { afc_can_reject_treaty = yes }
custom_effect_tooltip = afc_can_rejected_tt
}'''),
    ('这份请求已经失效', '''trigger = { NOT = { CAN = { ''' + valid_treaty + ''' } } }
CAN = { clr_country_flag = afc_can_treaty_pending }''')])
event(203, '加拿大在争议中独立', '加拿大已实际解除附属关系。此前被拒绝的独立请求最终演变为决裂；若加拿大仍在我国阵营，将退出阵营，我国取得对加拿大的吞并战争目标。', [('我们不会忘记这件事', '')], extra='''immediate = {
 if = {
  limit = { CAN = { exists = yes is_subject = no } NOT = { has_war_with = CAN } }
  create_wargoal = { type = annex_everything target = CAN }
 }
}
''')
event(204, '加拿大完成独立进程', '加拿大的过渡安排或自治进程已经结束，双方不再维持附属关系。剩余工业贡献与行政费用一并停止。', [('确认新的关系', '')])
write('events/afc_canada_events.txt', '\n\n'.join(events))
write('common/dynamic_modifiers/afc_canada_modifiers.txt', '''afc_can_transition_adjustment = {
 icon = GFX_idea_unknown
 enable = { tag = CAN has_country_flag = afc_can_transition is_subject_of = ENG has_autonomy_state = afc_autonomy_transition }
 cic_to_overlord_factor = afc_can_share_adjustment
 mic_to_overlord_factor = afc_can_share_adjustment
}
afc_can_trade_settlement = {
 icon = GFX_idea_unknown
 enable = { always = yes }
 consumer_goods_factor = -0.20
}''')

decisions = ''
for p, (days, manpower, admin, adjustment, pp) in enumerate(tiers):
    guard = f'tag = CAN is_subject_of = ROOT check_variable = {{ afc_can_p = {p} }} NOT = {{ has_country_flag = afc_transition_used }}'
    decisions += block(f'afc_can_transition_p{p}', f'''icon = generic_construction
target_array = subjects
visible = {{ tag = ENG }}
target_trigger = {{ FROM = {{ {guard} }} }}
available = {{ tag = ENG FROM = {{ {guard} NOT = {{ has_dynamic_modifier = {{ modifier = afc_subject_exploitation_penalty }} }} }} }}
cost = {pp}
fire_only_once = no
complete_effect = {{ custom_effect_tooltip = afc_can_transition_p{p}_tt hidden_effect = {{ afc_can_begin_transition = yes }} }}
ai_will_do = {{ factor = 0 }}''')
    loc(f'afc_can_transition_p{p}', '批准加拿大过渡独立')
    loc(f'afc_can_transition_p{p}_desc', f'按当前协商进度签署有限期过渡协议。费用为{pp}政治点；加拿大承担的工厂贡献、人力让步与英国行政消耗均随进度降低。')
    loc(f'afc_can_transition_p{p}_tt', f'加拿大在{days}天后独立；期间贡献{round((.6+adjustment)*100)}%民工和军工，签约时一次转交现有人力的{manpower/10:g}%；英国每日消耗{admin:g}政治点。协商进度继续提高时下调未来负担，不返还已支付费用。')
write('common/decisions/afc_canada_transition.txt', block('afc_subject_administration', decisions))

for key, value in {
    'afc_can_north_american_federation': '北美联邦', 'afc_can_commonwealth_allies': '同盟国',
    'afc_can_progress_1_tt': '推进独立协商，减轻双方的过渡负担。',
    'afc_can_progress_2_tt': '大幅推进独立协商，减轻双方的过渡负担。',
    'afc_can_daily_autonomy_tt': '每日增加5自治度；满当前自治等级后自动提升，直到实际独立。更换宗主后停止。',
    'afc_can_rejection_autonomy': '独立条约遭拒',
    'afc_can_rejected_tt': '加拿大暂时保持附属：自治度立即增加500，此后每日增加5直至独立。实际独立时退出英国阵营，英国取得吞并战争目标。',
    'afc_can_transition_adjustment': '加拿大协商减负',
    'afc_can_transition_adjustment_desc': '在基础过渡工业贡献之上，按加拿大协商进度降低贡献。',
    'afc_can_trade_settlement': '英加独立贸易安排',
    'afc_can_trade_settlement_desc': '同意加拿大独立后达成的经济安排，消费品工厂系数降低20%，持续180天。',
}.items():
    loc(key, value)
for language in ('simp_chinese', 'english'):
    # English locale deliberately supplies the original Chinese authored text as fallback.
    write(f'localisation/{language}/afc_canada_l_{language}.yml', 'l_' + language + ':\n' + '\n'.join(f' {key}:0 "{value}"' for key, value in LOC.items()), bom=True)
print('Canada: 24 focuses, events, effects, transition tiers and localization generated.')
