"""Bounded script execution; not a substitute for an HOI4 engine run."""
import unittest
import re
from test_colonial_scripts import ROOT, parse, get, compare


class World:
    def __init__(self):
        self.countries = [dict(pp=1000, coastal=True, exists=True, flags=set(), stability=0, events=0) for _ in range(2)]
        self.holder = dict(pp=0, coastal=True, exists=True, flags=set(), stability=0, events=0)
        self.states = [dict(owner=self.holder, controller=self.holder, flags={'afc_antarctica_state'}, variables={}, cores=set(), timers={}) for _ in range(8)]
        self.effects = parse(ROOT / 'common/scripted_effects/afc_antarctica_effects.txt')
        self.triggers = parse(ROOT / 'common/scripted_triggers/afc_antarctica_triggers.txt')
        self.roll = True

    def scope(self, key, s, root, prev, target):
        if key == 'ANT': return self.holder
        if key == 'ROOT': return root
        if key == 'FROM': return target
        if key == 'PREV': return prev
        if key == 'OWNER': return s['owner']
        if key.startswith('var:'): return s['variables'].get(key[4:])
        raise ValueError(key)

    def matches(self, block, s, root, prev=None, target=None):
        for k, op, v in block:
            if k in ('NOT', 'OR', 'AND'):
                vals = [self.matches([x], s, root, prev, target) for x in v]
                ok = not any(vals) if k == 'NOT' else (any(vals) if k == 'OR' else all(vals))
            elif k in ('ROOT', 'FROM', 'PREV') or k.startswith('var:'):
                other = self.scope(k, s, root, prev, target)
                ok = other is not None and self.matches(v, other, root, s, target)
            elif k == 'any_country': ok = any(self.matches(v, c, root, s, target) for c in self.countries)
            elif k == 'any_owned_state':
                home = dict(owner=s, controller=s, coastal=s['coastal'], flags=set(), cores={id(s)}, population=0)
                ok = any(self.matches(v, st, root, s, target) for st in [home] + [st for st in self.states if st['owner'] is s])
            elif k == 'any_state': ok = any(self.matches(v, st, root, s, target) for st in self.states)
            elif k == 'is_subject': ok = s.get('subject', False) == (v == 'yes')
            elif k == 'state_population': ok = compare(s.get('population', 0), op, float(v))
            elif k == 'is_on_continent': ok = s.get('continent') == v
            elif k == 'has_country_flag': ok = v in s['flags']
            elif k == 'has_dynamic_modifier': ok = get(v, 'modifier') in s.get('modifiers', set())
            elif k == 'is_coastal': ok = s.get('coastal', False) == (v == 'yes')
            elif k == 'has_state_flag': ok = v in s['flags']
            elif k == 'has_resistance': ok = s.get('resistance_active', False) == (v == 'yes')
            elif k == 'exists': ok = s['exists'] == (v == 'yes')
            elif k == 'tag': ok = s is self.scope(v, s, root, prev, target)
            elif k in ('is_owned_by', 'is_controlled_by', 'is_core_of'):
                c = self.scope(v, s, root, prev, target)
                ok = id(c) in s['cores'] if k == 'is_core_of' else s['owner' if k == 'is_owned_by' else 'controller'] is c
            elif k in ('political_power', 'has_political_power'): ok = compare(s['pp'], op, float(v))
            elif k.startswith('afc_'): ok = self.matches(get(self.triggers, k), s, root, prev, target)
            else: raise ValueError('unsupported trigger ' + k)
            if not ok: return False
        return True

    def execute(self, block, s, root, prev=None, target=None):
        branch = False
        for k, _, v in block:
            if k == 'if':
                branch = self.matches(get(v, 'limit'), s, root, prev, target)
                if branch:
                    self.execute([x for x in v if x[0] != 'limit'], s, root, prev, target)
            elif k == 'else':
                if not branch: self.execute(v, s, root, prev, target)
            elif k in ('ROOT', 'FROM', 'PREV') or k.startswith('var:'):
                self.execute(v, self.scope(k, s, root, prev, target), root, s, target)
            elif k in ('every_state', 'every_owned_state'):
                for state in [st for st in self.states if k == 'every_state' or st['owner'] is s]:
                    if self.matches(get(v, 'limit'), state, root, s, target):
                        self.execute([x for x in v if x[0] != 'limit'], state, root, s, target)
            elif k == 'random_owned_state':
                choices = [st for st in self.states if st['owner'] is s and self.matches(get(v, 'limit'), st, root, s, target)]
                if choices: self.execute([x for x in v if x[0] != 'limit'], choices[0], root, s, target)
            elif k == 'set_variable':
                value = v[0][2]
                if value == 'state_population_k': value = s.get('population', 0) / 1000
                else:
                    try: value = float(value)
                    except ValueError: value = self.scope(value, s, root, prev, target)
                s['variables'][v[0][0]] = value
            elif k == 'multiply_variable': s['variables'][v[0][0]] *= float(v[0][2])
            elif k == 'divide_variable': s['variables'][v[0][0]] /= float(v[0][2])
            elif k == 'clamp_variable':
                name = get(v, 'var')
                s['variables'][name] = max(float(get(v, 'min')), min(float(get(v, 'max')), s['variables'][name]))
            elif k == 'add_dynamic_modifier': s.setdefault('modifiers', set()).add(get(v, 'modifier'))
            elif k == 'add_manpower': s['population'] = s.get('population', 0) + int(v)
            elif k == 'set_country_flag': s['flags'].add(v)
            elif k == 'clear_variable': s['variables'].pop(v, None)
            elif k == 'set_state_flag':
                flag = get(v, 'flag') if isinstance(v, list) else v
                s['flags'].add(flag)
                if isinstance(v, list): s['timers'][flag] = int(get(v, 'days'))
            elif k == 'clr_state_flag': s['flags'].discard(v); s['timers'].pop(v, None)
            elif k == 'add_political_power': s['pp'] += int(v)
            elif k == 'add_stability': s['stability'] += float(v)
            elif k == 'transfer_state':
                state = self.scope(v, s, root, prev, target)
                if state['controller'] is None:
                    raise RuntimeError('HOI4 1.19 cannot transfer an uncontrolled province')
                state['owner'] = state['controller'] = s
            elif k == 'add_core_of': s['cores'].add(id(self.scope(v, s, root, prev, target)))
            elif k == 'set_state_category': s['category'] = v
            elif k == 'force_disable_resistance': s['no_resistance'] = True
            elif k == 'cancel_resistance':
                if not s.get('resistance_active', False): raise RuntimeError('No resistance to cancel')
                s['resistance_active'] = False
            elif k == 'random':
                assert get(v, 'chance') == '5'
                if self.roll: self.execute([x for x in v if x[0] != 'chance'], s, root, prev, target)
            elif k == 'country_event':
                s['events'] += 1
                s.setdefault('event_ids', []).append(get(v, 'id'))
            elif k.startswith('afc_'): self.execute(get(self.effects, k), s, root, prev, target)
            else: raise ValueError('unsupported effect ' + k)

    def act(self, effect, country=0, state=0):
        c = self.countries[country]
        self.execute(get(self.effects, effect), c, c, target=self.states[state])

    def day(self):
        for s in self.states:
            for flag in list(s['timers']):
                s['timers'][flag] -= 1
                if s['timers'][flag] == 0: del s['timers'][flag]; s['flags'].discard(flag)
        for c in self.countries:
            if c['exists']: self.execute(get(self.effects, 'afc_antarctica_daily'), c, c)


class AntarcticaGameplayTests(unittest.TestCase):
    def test_holder_and_legacy_unowned_states_cannot_colonize(self):
        w = World()
        self.assertFalse(w.matches(get(w.triggers, 'afc_antarctica_coastal_country'), w.holder, w.holder))
        w.states[0]['owner'] = w.states[0]['controller'] = None
        w.act('afc_antarctica_instant')
        self.assertEqual(w.countries[0]['pp'], 1000)

    def test_last_state_transfer_and_no_shell_cores(self):
        w = World(); w.countries[0]['pp'] = 3000; w.roll = False
        for i in range(8): w.act('afc_antarctica_instant', state=i)
        self.assertEqual(w.countries[0]['pp'], 600)
        for s in w.states:
            self.assertIs(s['controller'], w.countries[0])
            self.assertEqual(s['cores'], set())
            self.assertTrue(s['no_resistance'])

    def test_pp_guards_use_native_has_political_power_trigger(self):
        for path in (ROOT / 'common/decisions/afc_antarctica_decisions.txt',
                     ROOT / 'common/scripted_effects/afc_antarctica_effects.txt'):
            source = path.read_text(encoding='utf-8')
            self.assertNotRegex(source, r'has_political_power\s*>=')
            self.assertTrue(set(re.findall(r'has_political_power\s*>\s*([\d.]+)', source)) >= {'199', '29.999', '299', '49'})
            self.assertNotRegex(source, r'(?<!has_)political_power\s*[<>]=')
            if path.name.endswith('decisions.txt'):
                self.assertEqual(source.count('has_political_power'), 9)

    def test_native_decision_wiring_and_coast_scope(self):
        categories = parse(ROOT / 'common/decisions/afc_antarctica_decisions.txt')
        ordinary = get(categories, 'afc_antarctica_category')
        rapid = get(categories, 'afc_antarctica_rapid_category')
        self.assertEqual([x[0] for x in rapid], ['afc_antarctica_rapid'])
        self.assertNotIn('afc_antarctica_rapid', [x[0] for x in ordinary])
        decisions = ordinary + rapid
        for name, effect in [('afc_antarctica_expedition', 'afc_antarctica_start'), ('afc_antarctica_rapid', 'afc_antarctica_instant'), ('afc_antarctica_cancel_expedition', 'afc_antarctica_cancel'), ('afc_antarctica_incorporate', 'afc_antarctica_core')]:
            decision = get(decisions, name)
            self.assertEqual(get(decision, 'cost'), '0')
            completion = get(decision, 'complete_effect')
            if effect != 'afc_antarctica_core':
                completion = get(completion, 'hidden_effect')
            self.assertEqual(get(completion, effect), 'yes')
            self.assertEqual(get(decision, 'state_target'), 'any_owned_state' if effect.endswith('_core') else 'yes')
        coast = get(get(World().triggers, 'afc_antarctica_coastal_country'), 'any_owned_state')
        self.assertEqual(get(coast, 'is_coastal'), 'yes')
        self.assertEqual(get(coast, 'is_controlled_by'), 'PREV')
        actions = get(parse(ROOT / 'common/on_actions/afc_antarctica_on_actions.txt'), 'on_actions')
        daily_effect = get(get(actions, 'on_daily'), 'effect')
        guarded = next(value for key, _, value in daily_effect if key == 'if')
        self.assertEqual(get(guarded, 'afc_antarctica_daily'), 'yes')

    def test_reservation_race_and_120_days(self):
        w = World(); w.act('afc_antarctica_start'); w.act('afc_antarctica_start'); w.act('afc_antarctica_instant', 1)
        self.assertEqual([c['pp'] for c in w.countries], [800, 1000])
        for _ in range(119): w.day()
        self.assertIs(w.states[0]['owner'], w.holder)
        w.day(); self.assertIs(w.states[0]['owner'], w.countries[0]); self.assertEqual(w.countries[0]['events'], 1)
        w.day(); self.assertEqual(w.countries[0]['events'], 1)

    def test_owner_changes_reconcile_capacity_and_allow_each_owner_to_core(self):
        w = World(); w.act('afc_antarctica_instant'); w.act('afc_antarctica_core')
        state = w.states[0]
        self.assertEqual(state['category'], 'afc_antarctic_core')
        state['owner'] = state['controller'] = w.countries[1]
        w.day()
        self.assertEqual(state['category'], 'afc_antarctic_colony')
        self.assertIn('afc_antarctica_colony', state['flags'])
        w.act('afc_antarctica_core', 1); w.act('afc_antarctica_core', 1)
        self.assertEqual(w.countries[1]['pp'], 950)
        self.assertEqual(state['category'], 'afc_antarctic_core')
        state['owner'] = state['controller'] = w.countries[0]
        w.day(); w.act('afc_antarctica_core')
        self.assertEqual(w.countries[0]['pp'], 650)
        self.assertEqual(state['category'], 'afc_antarctic_core')
        self.assertNotIn('afc_antarctica_colony', state['flags'])
        self.assertTrue(state['no_resistance']); self.assertFalse(state.get('resistance_active', False))
        self.assertEqual(w.countries[0]['events'] + w.countries[1]['events'], 1)

    def test_coastal_eligibility_uses_scoped_country_not_outer_root(self):
        w = World()
        self.assertTrue(w.matches(get(w.triggers, 'afc_antarctica_coastal_country'), w.countries[0], w.countries[1]))

    def test_cancel_refunds_only_claimant_once(self):
        w = World(); w.act('afc_antarctica_start'); w.act('afc_antarctica_cancel', 1)
        self.assertEqual(w.countries[0]['pp'], 800)
        w.act('afc_antarctica_cancel'); w.act('afc_antarctica_cancel')
        self.assertEqual(w.countries[0]['pp'], 1000)
        w.act('afc_antarctica_instant', 1); self.assertIs(w.states[0]['owner'], w.countries[1])

    def test_loss_of_coast_annexation_and_external_owner(self):
        for change in ('coast', 'annex', 'owner'):
            w = World(); w.act('afc_antarctica_start')
            if change == 'coast': w.countries[0]['coastal'] = False
            if change == 'annex': w.countries[0]['exists'] = False
            if change == 'owner': w.states[0]['owner'] = w.countries[1]
            w.day(); self.assertNotIn('afc_antarctica_reserved', w.states[0]['flags']); self.assertEqual(w.countries[0]['pp'], 1000)

    def test_core_cost_spam_and_control(self):
        w = World(); w.act('afc_antarctica_instant'); w.act('afc_antarctica_instant')
        self.assertEqual(w.countries[0]['pp'], 700)
        w.states[0]['controller'] = w.countries[1]; w.act('afc_antarctica_core'); self.assertEqual(w.countries[0]['pp'], 700)
        w.states[0]['controller'] = w.countries[0]; w.act('afc_antarctica_core'); w.act('afc_antarctica_core')
        self.assertEqual(w.countries[0]['pp'], 650); self.assertEqual(w.states[0]['category'], 'afc_antarctic_core')
        self.assertTrue(w.states[0]['no_resistance'])

    def test_eligibility_funds_and_independent_rolls(self):
        w = World(); w.countries[0]['coastal'] = False; w.act('afc_antarctica_start'); self.assertEqual(w.countries[0]['pp'], 1000)
        w.countries[0]['coastal'] = True; w.countries[0]['pp'] = 199; w.act('afc_antarctica_start'); self.assertEqual(w.countries[0]['pp'], 199)
        w.countries[0]['pp'] = 1000; w.roll = False; w.act('afc_antarctica_instant'); w.roll = True; w.act('afc_antarctica_instant', state=1)
        self.assertEqual(w.countries[0]['events'], 1)

    def test_categories_and_event_rewards(self):
        cats = get(parse(ROOT / 'common/state_category/afc_antarctica.txt'), 'state_categories')
        self.assertEqual(get(get(cats, 'afc_antarctic_colony'), 'local_building_slots'), '2')
        self.assertEqual(get(get(cats, 'afc_antarctic_core'), 'local_building_slots'), '5')
        event = get(parse(ROOT / 'events/afc_antarctica_events.txt'), 'country_event')
        reward = get(event, 'immediate'); self.assertEqual(get(reward, 'add_political_power'), '50'); self.assertEqual(get(reward, 'add_stability'), '0.05')


if __name__ == '__main__': unittest.main()
