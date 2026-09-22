"""Canada draft regressions. These inspect scripts; they do not emulate HOI4."""
import json
import unittest
from decimal import Decimal
from test_colonial_scripts import ROOT, parse, get, execute


class CanadaTests(unittest.TestCase):
    def setUp(self):
        self.nodes = json.loads((ROOT / 'docs/canada/user-draft-2026-09-20.json').read_text(encoding='utf-8-sig'))['nodes']
        self.focuses = {get(b, 'id'): b for k, _, b in parse(ROOT / 'common/national_focus/afc_canada_shared.txt') if k == 'shared_focus'}
        self.effects = parse(ROOT / 'common/scripted_effects/afc_canada_effects.txt')

    def test_all_24_titles_durations_and_parent_edges(self):
        self.assertEqual(len(self.focuses), 24)
        for node in self.nodes:
            focus = self.focuses['afc_can_' + node['id'].lower()]
            self.assertAlmostEqual(float(get(focus, 'cost')) * 7, node['days'], places=4)
            edges = [v for k, _, b in focus if k == 'prerequisite' for n, _, v in b if n == 'focus']
            self.assertEqual(set(edges), {'afc_can_' + p.lower() for p in node['parents']})
            if node['mode'] == 'any':
                self.assertEqual(sum(k == 'prerequisite' for k, _, _ in focus), 1)

    def test_no_british_event_means_no_event_reward(self):
        for nid in ('a02', 'b02', 'b04', 'd01', 'f04'):
            reward = str(get(self.focuses['afc_can_' + nid], 'completion_reward'))
            self.assertNotIn('country_event', reward)

    def test_factory_gifts_go_only_to_britain(self):
        for nid, building in [('c02', 'industrial_complex'), ('c03', 'arms_factory')]:
            gift = get(get(get(self.focuses['afc_can_' + nid], 'completion_reward'), 'ENG'), 'add_offsite_building')
            self.assertEqual(get(gift, 'type'), building)
            self.assertEqual(get(gift, 'level'), '2')

    def test_tier_arithmetic_and_cap(self):
        settings = get(self.effects, 'afc_can_set_terms')
        expected = [(360, 150, 1, 0), (300, 120, .85, -.1), (240, 90, .7, -.2),
                    (180, 60, .55, -.3), (120, 30, .4, -.4), (90, 0, .25, -.45), (60, 0, .1, -.5)]
        for p in range(10):
            values = {'afc_can_p': Decimal(p)}
            execute(settings, values, set(), self.effects)
            days, manpower, admin, adjustment = expected[min(p, 6)]
            self.assertEqual(values['afc_can_p'], min(p, 6))
            for name, value in [('days', days), ('manpower_rate', manpower), ('admin', admin), ('share_adjustment', adjustment)]:
                self.assertEqual(values['afc_can_' + name], Decimal(str(value)))

    def test_refusal_remains_subject_and_growth_is_five(self):
        rejection = get(self.effects, 'afc_can_reject_treaty')
        self.assertNotIn('set_autonomy', str(rejection))
        self.assertEqual(get(get(rejection, 'add_autonomy_score'), 'value'), '500')
        growth = get(self.effects, 'afc_can_daily_growth')
        self.assertEqual(get(get(growth, 'add_autonomy_score'), 'value'), '5')

    def test_original_tree_and_fallback_include_branch(self):
        for path in ('canada.txt', 'afc_canada_fallback.txt'):
            tree = get(parse(ROOT / 'common/national_focus' / path), 'focus_tree')
            self.assertEqual(get(tree, 'shared_focus'), 'afc_can_a01')
        original = get(parse(ROOT / 'common/national_focus/canada.txt'), 'focus_tree')
        self.assertGreater(sum(k == 'focus' for k, _, _ in original), 50)

    def test_independent_canada_keeps_domestic_rewards(self):
        for nid in ('a02', 'a03', 'a04', 'b01', 'b02'):
            focus = self.focuses['afc_can_' + nid]
            self.assertNotIn('bypass', [k for k, _, _ in focus])
            self.assertIn(('is_subject', '=', 'no'), get(get(focus, 'available'), 'OR'))
            progress = get(get(focus, 'completion_reward'), 'if')
            self.assertEqual(get(get(progress, 'limit'), 'is_subject_of'), 'ENG')

    def test_construction_uses_engine_continent_trigger(self):
        for nid in ('d01', 'd02', 'd03', 'd04', 'f04'):
            focus = self.focuses['afc_can_' + nid]
            state = get(get(focus, 'available'), 'any_owned_state')
            self.assertEqual(get(state, 'is_on_continent'), 'north_america')
            self.assertEqual(get(state, 'is_owned_by'), 'CAN')
            self.assertEqual(get(state, 'is_controlled_by'), 'CAN')

    def test_delayed_war_choice_rechecks_war_and_subject(self):
        events = parse(ROOT / 'events/afc_canada_events.txt')
        choice = next(b for k, _, b in events if k == 'country_event' and get(b, 'id') == 'afc_can.100')
        for option in [b for k, _, b in choice if k == 'option'][:2]:
            trigger = get(option, 'trigger')
            self.assertEqual(get(trigger, 'is_subject_of'), 'ENG')
            self.assertEqual(get(get(trigger, 'ENG'), 'has_war_with'), 'GER')

    def test_remaining_days_shorten_without_restarting(self):
        progress = get(self.effects, 'afc_can_progress_changed')
        update = get(get(progress, 'if'), 'if')
        for old, new, expected in [(100,60,60), (20,60,20), (60,60,60)]:
            values = {'afc_can_remaining': Decimal(old), 'afc_can_days': Decimal(new)}
            execute([('if','=',update)], values, set(), self.effects)
            self.assertEqual(values['afc_can_remaining'], expected)

    def test_all_tier_manpower_is_conserved(self):
        start = get(self.effects, 'afc_can_begin_transition')
        subject = [b for k, _, b in start if k == 'FROM'][-1]
        arithmetic = [e for e in subject if e[0] in ('set_variable','multiply_variable','round_variable')]
        for p in range(7):
            for pool in (0, 1, 1000, 100000):
                values = {'afc_can_p': Decimal(p), 'manpower_k': Decimal(pool)/1000}
                execute(get(self.effects, 'afc_can_set_terms'), values, set(), self.effects)
                execute(arithmetic[:-1], values, set(), self.effects)
                gift = values['afc_transition_manpower']
                self.assertGreaterEqual(gift, 0)
                self.assertLessEqual(gift, pool)
                execute(arithmetic[-1:], values, set(), self.effects)
                self.assertEqual(gift + values['afc_transition_manpower'], 0)

    def test_british_refusal_has_no_immediate_faction_or_wargoal_change(self):
        rejection = str(get(self.effects, 'afc_can_reject_treaty'))
        for forbidden in ('set_autonomy', 'remove_from_faction', 'create_wargoal'):
            self.assertNotIn(forbidden, rejection)

    def test_faction_rename_is_guarded_by_original_template(self):
        usa = get(get(self.effects, 'afc_can_north_america'), 'USA')
        rename = get(usa, 'else_if')
        self.assertEqual(get(get(rename, 'limit'), 'has_faction_template'), 'faction_template_usa_commonwealth')
        self.assertEqual(get(get(rename, 'faction_leader'), 'set_faction_name'), 'afc_can_north_american_federation')

    def test_choice_effects_revalidate_even_if_ui_is_stale(self):
        for k, _, evt in parse(ROOT / 'events/afc_canada_events.txt'):
            if k != 'country_event' or get(evt, 'id') not in ('afc_can.100', 'afc_can.200'):
                continue
            for option in [b for n, _, b in evt if n == 'option'][:2]:
                self.assertEqual(get(option, 'trigger'), get(get(option, 'if'), 'limit'))

    def test_british_events_are_queued_and_visible(self):
        calls = []
        def walk(entries, scope=None):
            for key, _, value in entries:
                if not isinstance(value, list):
                    continue
                if key == 'country_event' and scope == 'ENG':
                    calls.append(value)
                walk(value, key if key in ('ENG', 'CAN') else scope)
        for path in ('common/national_focus/afc_canada_shared.txt',
                     'common/scripted_effects/afc_canada_effects.txt', 'events/afc_canada_events.txt'):
            walk(parse(ROOT / path))
        self.assertGreater(len(calls), 15)
        events = {get(b, 'id'): b for k, _, b in parse(ROOT / 'events/afc_canada_events.txt') if k == 'country_event'}
        for call in calls:
            self.assertEqual(get(call, 'days'), '1')
            event = events[get(call, 'id')]
            self.assertNotIn(('hidden', '=', 'yes'), event)
            self.assertTrue(get(event, 'title'))
            self.assertTrue(get(event, 'desc'))
            self.assertTrue(get(event, 'option'))

    def test_focus_prose_has_no_appended_author_notes(self):
        import re
        text = (ROOT / 'localisation/simp_chinese/afc_canada_l_simp_chinese.yml').read_text(encoding='utf-8-sig')
        for node in self.nodes:
            key = 'afc_can_' + node['id'].lower() + '_desc'
            actual = re.search(r'^ ' + key + r':0 "(.*)"$', text, re.M)[1]
            self.assertEqual(actual, node['description'].strip().replace('"', '”').replace('\n', r'\n'))

    def test_icons_match_native_sprites_and_are_varied(self):
        import re
        from pathlib import Path
        icons = {get(b, 'icon') for b in self.focuses.values()}
        self.assertGreaterEqual(len(icons), 20)
        native = Path('D:/SteamLibrary/steamapps/common/Hearts of Iron IV/interface/goals.gfx')
        if not native.exists():
            self.skipTest('Installed game sprite registry is unavailable')
        names = set(re.findall(r'name\s*=\s*"([^"]+)"', native.read_text(encoding='utf-8-sig')))
        self.assertFalse(icons - names, icons - names)

    def test_player_tooltips_hide_internal_negotiation_variables(self):
        import re
        text = (ROOT / 'localisation/simp_chinese/afc_canada_l_simp_chinese.yml').read_text(encoding='utf-8-sig')
        for number in (1, 2):
            line = re.search(r'^ afc_can_progress_' + str(number) + r'_tt:0 "(.*)"$', text, re.M)[1]
            self.assertNotIn('afc_can_p', line)
            self.assertNotIn('P', line)
            self.assertNotIn('当前', line)

    def test_no_literal_escaped_indentation_in_decisions(self):
        for path in (ROOT / 'common/decisions').rglob('*.txt'):
            self.assertFalse(any(line.lstrip().startswith(r'\t') for line in path.read_text(encoding='utf-8-sig').splitlines()), path)

    def test_ai_plans_interleave_sovereignty_branch_with_vanilla_focuses(self):
        plan_paths = [ROOT / 'common/ai_strategy_plans/CAN_historical_strategy_plan.txt',
                      ROOT / 'common/ai_strategy_plans/CAN_alternate_strategy_plan.txt']
        branch = {'afc_can_' + node['id'].lower() for node in self.nodes}
        for path in plan_paths:
            self.assertTrue(path.exists(), path)
            plans = parse(path)
            self.assertTrue(plans, path)
            for _, _, plan in plans:
                focuses = [name for name, _, _ in get(plan, 'ai_national_focuses')]
                self.assertTrue(branch <= set(focuses), path)
                self.assertGreaterEqual(sum(name.startswith('CAN_') for name in focuses), 20)
                run = 0
                for name in focuses:
                    run = run + 1 if name.startswith('afc_can_') else 0
                    self.assertLessEqual(run, 3, (path, focuses))

    def test_ai_branch_order_never_asks_for_unmet_parent(self):
        parent_map = {}
        for node in self.nodes:
            parent_map['afc_can_' + node['id'].lower()] = {'afc_can_' + parent.lower() for parent in node['parents']}
        for path in (ROOT / 'common/ai_strategy_plans/CAN_historical_strategy_plan.txt',
                     ROOT / 'common/ai_strategy_plans/CAN_alternate_strategy_plan.txt'):
            for _, _, plan in parse(path):
                focuses = [name for name, _, _ in get(plan, 'ai_national_focuses')]
                positions = {name: index for index, name in enumerate(focuses)}
                for focus, parents in parent_map.items():
                    self.assertTrue(all(positions[parent] < positions[focus] for parent in parents),
                                    (path, focus, parents))

    def test_historical_ai_prefers_british_treaty_before_usa_branch(self):
        plans = parse(ROOT / 'common/ai_strategy_plans/CAN_historical_strategy_plan.txt')
        focuses = [name for name, _, _ in get(plans[0][2], 'ai_national_focuses')]
        self.assertLess(focuses.index('afc_can_f02'), focuses.index('afc_can_e01'))
        self.assertLess(focuses.index('afc_can_f02'), focuses.index('afc_can_f01'))

    def test_daily_cleanup_skips_independent_canada(self):
        daily = get(parse(ROOT / 'common/scripted_effects/afc_canada_effects.txt'), 'afc_can_daily')
        not_eng = next(value for key, _, value in get(daily, 'if') if key == 'if' and
                       'is_subject_of' in str(get(value, 'limit')))
        independent = next(value for key, _, value in not_eng if key == 'if' and
                           get(value, 'limit') == [('is_subject', '=', 'no')])
        self.assertNotIn('afc_can_on_free', [key for key, _, _ in independent])
        self.assertNotIn('afc_can_cleanup', [key for key, _, _ in independent])
        guarded = next(value for key, _, value in independent if key == 'if')
        self.assertIn('OR', [key for key, _, _ in get(guarded, 'limit')])
        self.assertIn('has_country_flag', str(get(guarded, 'limit')))


if __name__ == '__main__':
    unittest.main()
