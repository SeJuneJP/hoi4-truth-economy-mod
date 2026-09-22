"""Exercise actual mod arithmetic and trigger blocks with a small script reader.

This is NOT the HOI4 engine: country creation, scope resolution, on_action timing,
occupation simulation and UI still require the in-game checklist in README.md.
Unsupported statements fail rather than being silently treated as executable.
"""
import re
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse(path):
    source = path.read_text(encoding="utf-8-sig")
    # Strip comments without stripping # inside quoted localization values.
    source = re.sub(r'"(?:\\.|[^"\\])*"|#[^\n]*', lambda m: '' if m[0].startswith('#') else m[0], source)
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|[{}]|>=|<=|[=<>]|[^\s{}=<>]+', source)
    pos = 0

    def block(nested=False):
        nonlocal pos
        result = []
        while pos < len(tokens) and tokens[pos] != '}':
            # Native focus search_filters and AI lists contain bare values.
            if nested and (pos + 1 == len(tokens) or tokens[pos + 1] not in ('=', '<', '>', '<=', '>=')):
                result.append((tokens[pos], 'item', None))
                pos += 1
                continue
            if pos + 2 >= len(tokens):
                raise ValueError(f'{path}: missing operator/value')
            key, op = tokens[pos:pos + 2]
            pos += 2
            if op not in ('=', '<', '>', '<=', '>='):
                raise ValueError(f'{path}: invalid operator {op}')
            if tokens[pos] == '{':
                pos += 1
                value = block(True)
            elif tokens[pos] != '}':
                value = tokens[pos]
                pos += 1
            else:
                raise ValueError(f'{path}: missing value for {key}')
            result.append((key, op, value))
        if nested:
            if pos == len(tokens):
                raise ValueError(f'{path}: unclosed block')
            pos += 1
        return result

    result = block()
    if pos != len(tokens):
        raise ValueError(f'{path}: unexpected closing brace')
    return result


def get(block, key):
    return next(value for name, _, value in block if name == key)


def compare(left, op, right):
    return {'=': left == right, '<': left < right, '>': left > right,
            '<=': left <= right, '>=': left >= right}[op]


def execute(block, values, modifiers, effects=None):
    if effects is None:
        effects = parse(ROOT / 'common/scripted_effects/afc_colonial_effects.txt')
        subject_path = ROOT / 'common/scripted_effects/afc_subject_effects.txt'
        if subject_path.exists():
            effects += parse(subject_path)

    def number_of(value):
        try:
            return Decimal(value)
        except Exception:
            return values.get(value, Decimal(0))

    for key, _, value in block:
        if key in ('add_to_variable', 'subtract_from_variable', 'set_variable'):
            name, _, number = value[0]
            number = number_of(number)
            if key == 'set_variable':
                values[name] = number
            else:
                sign = -1 if key == 'subtract_from_variable' else 1
                values[name] = values.get(name, Decimal(0)) + sign * number
        elif key == 'clamp_variable':
            name = get(value, 'var')
            parameters = {k: v for k, _, v in value}
            values[name] = max(Decimal(parameters.get('min', '-Infinity')),
                               min(values[name], Decimal(parameters.get('max', 'Infinity'))))
        elif key == 'multiply_variable':
            name, _, number = value[0]
            values[name] *= number_of(number)
        elif key == 'round_variable':
            values[value] = values[value].to_integral_value()
        elif key == 'if':
            conditions = get(value, 'limit')
            assert all(k == 'check_variable' for k, _, _ in conditions)
            if all(compare(values.get(n, Decimal(0)), op, number_of(v))
                   for _, _, entries in conditions for n, op, v in entries):
                execute([entry for entry in value if entry[0] != 'limit'], values, modifiers, effects)
        elif key == 'add_dynamic_modifier':
            modifiers.add(get(value, 'modifier'))
        elif key == 'remove_dynamic_modifier':
            modifiers.discard(get(value, 'modifier'))
        elif key == 'force_update_dynamic_modifier':
            assert value == 'yes'
        elif key.startswith('afc_') and value == 'yes':
            execute(get(effects, key), values, modifiers, effects)
        else:
            raise ValueError(f'Unsupported effect in arithmetic harness: {key}')


def matches(block, state):
    for key, op, value in block:
        if key == 'NOT':
            passed = not matches(value, state)
        elif key == 'resistance':
            passed = compare(state.get('resistance', 0), op, float(value))
        elif key == 'check_variable':
            passed = all(compare(state.get(n, Decimal(0)), operator, Decimal(v)) for n, operator, v in value)
        elif key == 'custom_trigger_tooltip':
            passed = matches([entry for entry in value if entry[0] != 'tooltip'], state)
        elif key == 'has_resistance':
            passed = state.get('has_resistance', True) == (value == 'yes')
        elif key == 'has_state_flag':
            passed = value in state.get('flags', set())
        elif key == 'is_core_of':
            passed = value in state.get('cores', set())
        elif key in ('is_on_continent', 'is_controlled_by'):
            field = {'is_on_continent': 'continent', 'is_controlled_by': 'controller'}[key]
            passed = state[field] == value
        else:
            raise ValueError(f'Unsupported trigger in state harness: {key}')
        if not passed:
            return False
    return True


class ColonialScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.effects = parse(ROOT / 'common/scripted_effects/afc_colonial_effects.txt')
        cls.gain = get(cls.effects, 'afc_gain_exploitation_bonus')
        cls.tick = get(cls.effects, 'afc_tick_exploitation_bonus')
        cls.scan = get(get(cls.effects, 'afc_check_colonial_uprisings'), 'every_controlled_state')

    def test_first_click_and_both_caps(self):
        values, modifiers = {}, set()
        for clicks in range(1, 11):
            execute(self.gain, values, modifiers)
            self.assertEqual(values['afc_construction_bonus'], min(Decimal('.05') * clicks, Decimal('.20')))
            self.assertEqual(values['afc_exploitation_days'], min(30 * clicks, 120))
            self.assertIn('afc_colonial_exploitation', modifiers)

    def test_requested_duration_examples_at_speed_cap(self):
        for before, after in [(80, 110), (110, 120), (120, 120), (0, 30)]:
            with self.subTest(before=before):
                values = {'afc_construction_bonus': Decimal('.20'), 'afc_exploitation_days': Decimal(before)}
                execute(self.gain, values, set())
                self.assertEqual(values['afc_exploitation_days'], after)
                self.assertEqual(values['afc_construction_bonus'], Decimal('.20'))

    def test_expiration_and_restart(self):
        values, modifiers = {}, set()
        execute(self.gain, values, modifiers)
        for _ in range(29):
            execute(self.tick, values, modifiers)
        self.assertEqual(values['afc_exploitation_days'], 1)
        self.assertEqual(values['afc_construction_bonus'], Decimal('.05'))
        execute(self.tick, values, modifiers)
        self.assertEqual(values['afc_exploitation_days'], 0)
        self.assertEqual(values['afc_construction_bonus'], 0)
        self.assertNotIn('afc_colonial_exploitation', modifiers)
        execute(self.tick, values, modifiers)
        self.assertEqual(values['afc_exploitation_days'], 0)
        execute(self.gain, values, modifiers)
        self.assertEqual(values['afc_construction_bonus'], Decimal('.05'))
        self.assertEqual(values['afc_exploitation_days'], 30)

    def test_uprising_boundary_and_eligibility(self):
        condition = get(self.scan, 'limit')
        state = dict(continent='africa', controller='event_target:afc_colonizer',
                     flags={'afc_labor_exploitation_used'}, cores=set(), resistance=50)
        for patch, expected in [({}, True), ({'resistance': 49.99}, False),
                                ({'resistance': 80}, True), ({'flags': set()}, False),
                                ({'continent': 'europe'}, False),
                                ({'controller': 'other_country'}, False),
                                ({'cores': {'event_target:afc_colonizer'}}, False),
                                ({'has_resistance': False}, False)]:
            with self.subTest(patch=patch):
                self.assertEqual(matches(condition, state | patch), expected)

    def test_transfer_filter_excludes_foreign_control_and_non_african_cores(self):
        country = get(self.scan, 'every_possible_country')
        condition = get(get(country, 'every_core_state'), 'limit')
        # Inputs are already restricted to the selected country's core states.
        for continent, controller, expected in [
            ('africa', 'event_target:afc_colonizer', True),
            ('africa', 'other_country', False),
            ('europe', 'event_target:afc_colonizer', False),
            ('asia', 'other_country', False),
        ]:
            self.assertEqual(matches(condition, dict(continent=continent, controller=controller)), expected)

    def test_decision_hides_used_core_foreign_and_non_african_states(self):
        decision = get(get(parse(ROOT / 'common/decisions/afc_labor_exploitation.txt'),
                           'afc_colonial_administration'), 'afc_labor_exploitation')
        for block_name in ('target_trigger', 'available'):
            condition = get(get(decision, block_name), 'FROM')
            state = dict(continent='africa', controller='ROOT', cores=set(), flags=set())
            for patch, expected in [({}, True), ({'flags': {'afc_labor_exploitation_used'}}, False),
                                    ({'cores': {'ROOT'}}, False), ({'controller': 'other_country'}, False),
                                    ({'continent': 'europe'}, False)]:
                self.assertEqual(matches(condition, state | patch), expected)

    def test_all_script_files_parse(self):
        for folder in ('common', 'events'):
            for path in (ROOT / folder).rglob('*.txt'):
                with self.subTest(file=str(path)):
                    self.assertTrue(parse(path))

    def test_localisation_bom_keys_and_quotes(self):
        key_sets = {}
        for path in (ROOT / 'localisation').rglob('*.yml'):
            self.assertTrue(path.read_bytes().startswith(b'\xef\xbb\xbf'))
            lines = path.read_text(encoding='utf-8-sig').splitlines()
            keys = []
            for line in lines[1:]:
                match = re.fullmatch(r' ([A-Za-z0-9_.]+):0 "[^"\n]*"', line)
                self.assertIsNotNone(match, line)
                keys.append(match.group(1))
            self.assertEqual(len(keys), len(set(keys)))
            language = lines[0].strip()
            key_sets.setdefault(language, set()).update(keys)
        self.assertEqual(key_sets['l_english:'], key_sets['l_simp_chinese:'])

    def test_combined_bonus_cap_and_independent_expiry(self):
        refresh = get(self.effects, 'afc_refresh_construction_bonus')
        for direct, subject_days, total in [('.20', 100, '.30'), ('.05', 100, '.20'),
                                           ('0', 100, '.15'), ('.20', 0, '.20'), ('0', 0, '0')]:
            values = {'afc_construction_bonus': Decimal(direct), 'afc_subject_days': Decimal(subject_days)}
            modifiers = set()
            execute(refresh, values, modifiers)
            self.assertEqual(values['afc_total_construction_bonus'], Decimal(total))
            self.assertEqual('afc_colonial_exploitation' in modifiers, Decimal(total) > 0)

    def test_subject_autonomy_exactly_one_level(self):
        effects = parse(ROOT / 'common/scripted_effects/afc_autonomy_effects.txt')
        chain = get(effects, 'afc_raise_subject_one_level')
        self.assertEqual(chain[0][0], 'if')
        self.assertTrue(all(k == 'else_if' for k, _, _ in chain[1:]))
        cases = {
            'autonomy_integrated_puppet': 'autonomy_puppet',
            'autonomy_puppet': 'autonomy_colony',
            'autonomy_colony': 'autonomy_dominion',
            'autonomy_dominion': 'autonomy_free',
            'autonomy_reichskommissariat': 'autonomy_reichsprotectorate',
            'autonomy_wtt_imperial_protectorate': 'autonomy_wtt_imperial_associate',
            'autonomy_wtt_imperial_associate': 'autonomy_wtt_imperial_subject',
            'autonomy_wtt_imperial_subject': 'autonomy_free',
        }
        for original, expected in cases.items():
            selected = [b for _, _, b in chain
                        if get(get(get(b, 'limit'), 'FROM'), 'has_autonomy_state') == original]
            self.assertEqual(len(selected), 1)
            self.assertEqual(get(get(selected[0], 'set_autonomy'), 'autonomy_state'), expected)
        decision = (ROOT / 'common/decisions/afc_subject_exploitation.txt').read_text()
        self.assertNotIn('add_autonomy_score', decision)

    def test_subject_100_days_expires_without_removing_direct_bonus(self):
        effects = parse(ROOT / 'common/scripted_effects/afc_subject_effects.txt')
        tick = get(effects, 'afc_tick_subject_exploitation')
        values = {'afc_construction_bonus': Decimal('.20'), 'afc_subject_days': Decimal(100)}
        modifiers = {'afc_colonial_exploitation'}
        for _ in range(99):
            execute(tick, values, modifiers)
        self.assertEqual(values['afc_subject_days'], 1)
        self.assertEqual(values['afc_total_construction_bonus'], Decimal('.30'))
        execute(tick, values, modifiers)
        self.assertEqual(values['afc_subject_days'], 0)
        self.assertEqual(values['afc_total_construction_bonus'], Decimal('.20'))
        self.assertIn('afc_colonial_exploitation', modifiers)

    def test_exploitation_excludes_every_next_level_independence(self):
        eligibility = get(parse(ROOT / 'common/scripted_triggers/afc_subject_eligibility.txt'),
                          'afc_eligible_exploitation_subject')
        eligible = {value for key, _, value in get(eligibility, 'OR') if key == 'has_autonomy_state'}
        chain = get(parse(ROOT / 'common/scripted_effects/afc_autonomy_effects.txt'),
                    'afc_raise_subject_one_level')
        for _, _, branch in chain:
            source = get(get(get(branch, 'limit'), 'FROM'), 'has_autonomy_state')
            destination = get(get(branch, 'set_autonomy'), 'autonomy_state')
            with self.subTest(source=source):
                self.assertEqual(source in eligible, destination != 'autonomy_free')
        self.assertNotIn('autonomy_dominion', eligible)
        self.assertNotIn('autonomy_associated_dominion', eligible)
        self.assertIn('autonomy_colony', eligible)
        decision = get(get(parse(ROOT / 'common/decisions/afc_subject_exploitation.txt'),
                           'afc_subject_administration'), 'afc_exploit_african_subject')
        for block in ('target_trigger', 'available'):
            self.assertEqual(get(get(get(decision, block), 'FROM'), 'afc_eligible_exploitation_subject'), 'yes')

    def test_subject_global_lock_blocks_any_second_target(self):
        decision = get(get(parse(ROOT / 'common/decisions/afc_subject_exploitation.txt'),
                           'afc_subject_administration'), 'afc_exploit_african_subject')
        # This guard is outside FROM, so it applies to the overlord for ALL targets.
        guard = get(get(decision, 'available'), 'custom_trigger_tooltip')
        guard = [entry for entry in guard if entry[0] != 'tooltip']
        for remaining, allowed in [(0, True), (1, False), (50, False), (100, False)]:
            self.assertEqual(matches(guard, {'afc_subject_days': Decimal(remaining)}), allowed)

    def test_direct_expiry_preserves_subject_bonus(self):
        values = {'afc_construction_bonus': Decimal('.20'), 'afc_exploitation_days': Decimal(1),
                  'afc_subject_days': Decimal(50)}
        modifiers = {'afc_colonial_exploitation'}
        execute(self.tick, values, modifiers)
        self.assertEqual(values['afc_total_construction_bonus'], Decimal('.15'))
        self.assertIn('afc_colonial_exploitation', modifiers)

    def test_transition_manpower_transfer_amount_and_conservation(self):
        effects = parse(ROOT / 'common/scripted_effects/afc_transition_effects.txt')
        start = get(effects, 'afc_begin_transition_effect')
        subject = [value for name, _, value in start if name == 'FROM'][-1]
        arithmetic = [entry for entry in subject if entry[0] in ('set_variable', 'multiply_variable', 'round_variable')]
        for available, expected in [(0, 0), (1000, 150), (100000, 15000), (2, 0)]:
            values = {'manpower_k': Decimal(available) / 1000}
            execute(arithmetic[:-1], values, set())
            contribution = values['afc_transition_manpower']
            self.assertEqual(contribution, expected)
            execute(arithmetic[-1:], values, set())
            self.assertEqual(contribution + values['afc_transition_manpower'], 0)
            self.assertGreaterEqual(available + values['afc_transition_manpower'], 0)

    def test_administration_cost_recounts_without_accumulating(self):
        effects = parse(ROOT / 'common/scripted_effects/afc_transition_effects.txt')
        refresh = get(effects, 'afc_refresh_administration_cost')
        # Engine scope/filter selection remains an in-game check; execute actual
        # arithmetic once per matching subject, including after one disappears.
        per_subject = get(get(refresh, 'every_subject_country'), 'PREV')
        values, modifiers = {}, set()
        for count in (0, 1, 3, 3, 2, 0):
            execute([refresh[0]], values, modifiers)
            for _ in range(count):
                execute(per_subject, values, modifiers)
            # The Canada branch is separately tested; these are legacy subjects.
            execute([entry for entry in refresh if entry[0] == 'if' and all(k == 'check_variable' for k, _, _ in get(entry[2], 'limit'))], values, modifiers)
            self.assertEqual(values['afc_administration_pp'], -count)
            self.assertEqual('afc_administration_cost' in modifiers, count > 0)

    def test_transition_duration_factory_share_and_reconstruction(self):
        effects = parse(ROOT / 'common/scripted_effects/afc_transition_effects.txt')
        start = get(effects, 'afc_begin_transition_effect')
        subject = [value for name, _, value in start if name == 'FROM'][-1]
        self.assertEqual(get(get(subject, 'country_event'), 'days'), '360')
        finish = get(effects, 'afc_complete_transition_effect')
        body = get(finish, 'if')
        self.assertEqual(get(body, 'afc_grant_independence_reconstruction'), 'yes')
        grant = get(effects, 'afc_grant_independence_reconstruction')
        reconstruction = get(get(grant, 'if'), 'add_dynamic_modifier')
        self.assertEqual(get(reconstruction, 'days'), '180')
        self.assertEqual(get(reconstruction, 'modifier'), 'afc_independence_reconstruction')
        gate = get(body, 'limit')
        self.assertEqual(get(gate, 'is_subject_of'), 'var:afc_transition_overlord')
        state = get(parse(ROOT / 'common/autonomous_states/afc_transition.txt'), 'autonomy_state')
        modifiers = get(state, 'modifier')
        self.assertEqual(Decimal(get(modifiers, 'cic_to_overlord_factor')), Decimal('.60'))
        self.assertEqual(Decimal(get(modifiers, 'mic_to_overlord_factor')), Decimal('.60'))


if __name__ == '__main__':
    unittest.main()

