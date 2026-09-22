"""Execute production scripts with the bounded interpreter; engine QA is separate."""
import unittest
from test_antarctica_gameplay import World
from test_colonial_scripts import ROOT, get, parse


class PopulationTests(unittest.TestCase):
    def settled(self):
        w = World()
        w.roll = False
        w.act('afc_antarctica_instant')
        return w

    def donor(self, w, population=200000, continent='africa', core=False, controlled=True):
        c = w.countries[0]
        s = dict(owner=c, controller=c if controlled else w.countries[1], population=population,
                 continent=continent, flags=set(), cores={id(c)} if core else set(), variables={}, timers={})
        w.states.append(s)
        return s

    def test_subject_cannot_start_or_buy_and_pending_expedition_is_refunded(self):
        for effect in ('afc_antarctica_start', 'afc_antarctica_instant'):
            w = World(); w.countries[0]['subject'] = True; w.act(effect)
            self.assertEqual(w.countries[0]['pp'], 1000)
            self.assertIs(w.states[0]['owner'], w.holder)
        w = World(); w.act('afc_antarctica_start'); w.countries[0]['subject'] = True; w.day()
        self.assertEqual(w.countries[0]['pp'], 1000)
        self.assertNotIn('afc_antarctica_reserved', w.states[0]['flags'])

    def test_migration_prioritizes_africa_then_falls_back_and_conserves_population(self):
        w = self.settled()
        asia = self.donor(w, continent='asia')
        africa = self.donor(w, population=100000)
        w.act('afc_antarctica_migrate')
        self.assertEqual((africa['population'], asia['population'], w.states[0]['population']), (0, 200000, 100000))
        self.assertEqual(w.countries[0]['pp'], 670)
        w.act('afc_antarctica_migrate')
        self.assertEqual((asia['population'], w.states[0]['population']), (100000, 200000))
        self.assertEqual(w.countries[0]['pp'], 640)

    def test_invalid_donors_and_funds_never_charge_or_move_people(self):
        for problem in ('core', 'occupied', 'small', 'foreign', 'funds', 'fractional_funds', 'target_control', 'uncolonized'):
            with self.subTest(problem=problem):
                w = self.settled()
                source = self.donor(w, population=99999 if problem == 'small' else 100000,
                                    core=problem == 'core', controlled=problem != 'occupied')
                if problem == 'foreign': source['owner'] = w.countries[1]
                if problem == 'funds': w.countries[0]['pp'] = 29
                if problem == 'fractional_funds': w.countries[0]['pp'] = 29.9
                if problem == 'target_control': w.states[0]['controller'] = w.countries[1]
                if problem == 'uncolonized': w.states[0]['flags'].discard('afc_antarctica_colonized')
                before = w.countries[0]['pp'], source['population']
                w.act('afc_antarctica_migrate')
                self.assertEqual((w.countries[0]['pp'], source['population']), before)
                self.assertEqual(w.states[0].get('population', 0), 0)

    def test_exact_cost_and_no_recycling_antarctic_residents(self):
        w = self.settled(); self.donor(w, population=100000)
        w.countries[0]['pp'] = 30; w.act('afc_antarctica_migrate')
        self.assertEqual(w.countries[0]['pp'], 0)
        w.countries[0]['pp'] = 30; w.act('afc_antarctica_migrate')
        self.assertEqual(w.countries[0]['pp'], 30)
        self.assertEqual(w.states[0]['population'], 100000)

    def test_population_speed_is_monotonic_capped_and_refreshes_after_owner_change(self):
        w = self.settled(); s = w.states[0]
        for population, expected in [(0, -1), (1, .0000003), (100000, .03), (500000, .15), (1000000, .30), (5000000, .30), (0, -1)]:
            s['population'] = population; w.day()
            self.assertAlmostEqual(s['variables']['afc_antarctica_construction_bonus'], expected)
            self.assertIn('afc_antarctica_population_modifier', s['modifiers'])
        s['owner'] = s['controller'] = w.countries[1]; s['population'] = 200000; w.day()
        self.assertAlmostEqual(s['variables']['afc_antarctica_construction_bonus'], .06)
        modifier = get(parse(ROOT / 'common/dynamic_modifiers/afc_antarctica_population.txt'), 'afc_antarctica_population_modifier')
        self.assertEqual(get(modifier, 'state_production_speed_buildings_factor'), 'afc_antarctica_construction_bonus')

    def test_unification_requires_all_ownership_and_control_and_fires_once(self):
        w = World(); w.roll = False; w.countries[0]['pp'] = 3000
        for i in range(7): w.act('afc_antarctica_instant', state=i)
        w.day(); self.assertEqual(w.countries[0]['events'], 0)
        w.act('afc_antarctica_instant', state=7)
        self.assertEqual(w.countries[0]['event_ids'], ['afc_antarctica.2'])
        for _ in range(3): w.day()
        self.assertEqual(w.countries[0]['events'], 1)
        for s in w.states: s['owner'] = s['controller'] = w.countries[1]
        w.states[0]['controller'] = w.countries[0]; w.day()
        self.assertEqual(w.countries[1]['events'], 0)
        w.states[0]['controller'] = w.countries[1]; w.day()
        self.assertEqual(w.countries[1]['event_ids'], ['afc_antarctica.2'])
        for s in w.states: s['owner'] = s['controller'] = w.countries[0]
        w.day(); self.assertEqual(w.countries[0]['events'], 1)


if __name__ == '__main__': unittest.main()
