import sys
import unittest
import json
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from afc_economy_model import (  # noqa: E402
    AFRICA_PERSON_VALUE,
    FACTORY_VALUE_M,
    StateEconomy,
    country_industrial_factor,
    labor_factor,
    non_core_capture,
)
from economy_script_world import World, ROOT


class GameEconomyTests(unittest.TestCase):
    def test_production_scripts_handle_population_cases(self):
        w=World();c=w.country('ENG');s=w.state(c,c=2,person=15)
        for pop,factor,gdp in [(0,0,0),(200000,.5,463),(300000,.75,694.5),
                                (400000,1,926),(600000,1.2,1113),(1000000,1.2,1119)]:
            s.values['state_population_k']=Decimal(pop)/1000
            w.call('afc_econ_refresh_country',c)
            self.assertAlmostEqual(float(s.values['afc_econ_utilization']),factor)
            self.assertAlmostEqual(float(c.values['afc_econ_local_gdp_usd_m']),gdp)

    def test_capture_is_applied_once_and_core_changes_preserve_profile(self):
        w=World();c=w.country('ENG');s=w.state(c,pop=600000,c=2,core=False,person=15,productivity=.25)
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_local_gdp_usd_m'],Decimal(285))
        self.assertEqual(c.values['afc_econ_captured_gdp_usd_m'],Decimal('71.25'))
        self.assertEqual(c.values['afc_econ_effective_factories'],Decimal('.15'))
        s.values['compliance']=Decimal(100);w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_captured_gdp_usd_m'],Decimal('142.5'))
        s.cores.add(c);w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_captured_gdp_usd_m'],Decimal(285))
        self.assertEqual(s.values['afc_econ_productivity'],Decimal('.25'))

    def test_transfers_do_not_duplicate_gdp_and_empty_country_clears_output(self):
        w=World();a=w.country('ENG');b=w.country('FRA');s=w.state(a,pop=300000)
        w.call('afc_econ_refresh_country',a);w.call('afc_econ_refresh_country',b)
        total=a.values['afc_econ_local_gdp_usd_m']
        s.controller=b;s.flags.discard('afc_econ_cached')
        a.flags.add('afc_econ_dirty');b.flags.add('afc_econ_dirty')
        w.call('afc_econ_refresh_country',a);w.call('afc_econ_refresh_country',b)
        self.assertEqual(a.values['afc_econ_local_gdp_usd_m'],0)
        self.assertEqual(b.values['afc_econ_local_gdp_usd_m'],total)
        self.assertEqual(a.values['afc_econ_industrial_factor'],1)
        self.assertEqual(a.values['afc_econ_military_modifier'],0)

    def test_country_cache_invalidates_for_migration_damage_and_construction(self):
        w=World();c=w.country('ENG');donor=w.state(c,pop=400000);target=w.state(c,pop=0)
        w.call('afc_econ_refresh_country',c)
        before=c.values['afc_econ_local_gdp_usd_m']
        donor.values['state_population_k']-=100;target.values['state_population_k']+=100
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_local_gdp_usd_m'],before)
        self.assertEqual(donor.values['afc_econ_utilization'],Decimal('.75'))
        self.assertEqual(target.values['afc_econ_utilization'],Decimal('.25'))
        donor.values['non_damaged_building_level@industrial_complex']=Decimal(1)
        w.call('afc_econ_refresh_country',c)
        self.assertLess(c.values['afc_econ_local_gdp_usd_m'],before)
        target.values['building_level@arms_factory']=Decimal(1)
        target.values['non_damaged_building_level@arms_factory']=Decimal(1)
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(target.values['afc_econ_input_factories'],3)

    def test_refresh_does_not_advance_health_or_compound_output(self):
        w=World();c=w.country('JAP');w.state(c,productivity=.239)
        w.call('afc_econ_refresh_country',c)
        c.values['afc_econ_health']=Decimal(75)
        c.base['industrial_capacity_factory']=Decimal('.4')
        for _ in range(30): w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_health'],75)
        self.assertEqual(c.values['afc_econ_military_modifier'],Decimal('.05'))
        c.base['industrial_capacity_factory']=Decimal('.6')
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_military_modifier'],Decimal('.05'))

    def test_low_nominal_gdp_does_not_penalize_japan_or_reward_population(self):
        w=World()
        for tag,prod in [('JAP',.239),('CHI',.35),('SOV',.8),('MON',.12)]:
            c=w.country(tag);w.state(c,pop=10000000,productivity=prod)
            w.call('afc_econ_refresh_country',c)
            self.assertEqual(c.values['afc_econ_military_modifier'],0,tag)
            self.assertEqual(c.values['afc_econ_stability_modifier'],0,tag)

    def test_war_bombing_repairs_and_peace_affect_actual_gdp(self):
        w=World();c=w.country('JAP');s=w.state(c)
        w.call('afc_econ_refresh_country',c)
        start=c.values['afc_econ_captured_gdp_usd_m']
        c.at_war=True
        w.call('afc_econ_daily_tick',c)
        war=c.values['afc_econ_captured_gdp_usd_m']
        self.assertLess(war,start)
        self.assertEqual(c.values['afc_econ_gdp_trend'],-1)
        s.values['non_damaged_building_level@industrial_complex']=Decimal(0)
        w.call('afc_econ_daily_tick',c)
        damaged=c.values['afc_econ_captured_gdp_usd_m']
        self.assertLess(damaged,war)
        s.values['non_damaged_building_level@industrial_complex']=Decimal(2)
        c.at_war=False
        w.call('afc_econ_daily_tick',c)
        self.assertGreater(c.values['afc_econ_captured_gdp_usd_m'],damaged)
        self.assertEqual(c.values['afc_econ_gdp_trend'],1)

    def test_health_bounds_and_stable_at_equilibrium(self):
        w=World();c=w.country('USA');w.state(c)
        w.call('afc_econ_refresh_country',c)
        c.values['afc_econ_health']=Decimal(100)
        for _ in range(2): w.call('afc_econ_daily_tick',c)
        self.assertEqual(c.values['afc_econ_health'],100)
        self.assertEqual(c.values['afc_econ_gdp_trend'],0)
        self.assertEqual(c.values['afc_econ_military_modifier'],Decimal('.1'))
        c.values['afc_econ_health']=Decimal(0);c.at_war=True
        w.call('afc_econ_daily_tick',c)
        self.assertEqual(c.values['afc_econ_health'],0)
        self.assertEqual(c.values['afc_econ_military_modifier'],Decimal('-.1'))

    def test_top_ten_sorts_all_countries_with_ties_and_rebuilds(self):
        w=World()
        for i in range(12):
            c=w.country('C'+str(i));w.state(c,pop=400000+i*10000)
            w.call('afc_econ_refresh_country',c)
        w.countries[11].values['afc_econ_captured_gdp_usd_m']=w.countries[10].values['afc_econ_captured_gdp_usd_m']
        w.call('afc_econ_build_top_ten',w.countries[0])
        selected=[w.targets['afc_econ_top_'+str(i)] for i in range(1,11)]
        self.assertEqual(len(set(selected)),10)
        self.assertEqual(selected,sorted(w.countries,key=lambda c:c.values['afc_econ_captured_gdp_usd_m'],reverse=True)[:10])
        selected[0].exists=False
        w.countries[0].values['afc_econ_captured_gdp_usd_m']=Decimal(99999)
        w.call('afc_econ_build_top_ten',w.countries[0])
        self.assertIs(w.targets['afc_econ_top_1'],w.countries[0])
        self.assertNotIn(selected[0],w.targets.values())

    def test_dockyards_are_excluded_and_no_factory_population_is_not_zero(self):
        w=World();c=w.country('USA');s=w.state(c,pop=400000,c=0,person=15)
        s.values['building_level@dockyard']=Decimal(100)
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_local_gdp_usd_m'],6)
        self.assertEqual(c.values['afc_econ_industrial_factor'],1)

    def test_ranking_ties_and_new_country_listing(self):
        w=World();a=w.country('USA');b=w.country('ENG');w.state(a);w.state(b)
        for c in w.countries:w.call('afc_econ_refresh_country',c)
        for c in w.countries:w.call('afc_econ_rank_country',c)
        self.assertEqual(a.values['afc_econ_gdp_rank'],1)
        self.assertEqual(b.values['afc_econ_gdp_rank'],1)
        w.call('afc_econ_refresh_country',a)
        self.assertEqual(len(w.global_scope.values['afc_econ_countries']),2)

    def test_six_country_calibration_and_african_baseline(self):
        data=json.loads((ROOT/'docs/economy/baseline-1936.json').read_text())
        self.assertEqual(data['africa'],dict(states=125,population=149983365,civilians=22,military=5))
        for tag,cal in data['calibration'].items():
            w=World();c=w.country(tag)
            for r in data['states']:
                if r['owner']==tag and r['core']:
                    w.state(c,r['population'],r['civilians'],r['military'],person=r['person_value'],productivity=r['productivity'])
            w.call('afc_econ_refresh_country',c)
            self.assertAlmostEqual(float(c.values['afc_econ_core_gdp_usd_m']),cal['target_usd_m'],delta=cal['target_usd_m']*.002)


class EconomyModelTests(unittest.TestCase):
    def test_labor_examples(self):
        self.assertAlmostEqual(labor_factor(400_000, 2), 1.0)
        self.assertAlmostEqual(labor_factor(300_000, 2), 0.75)
        self.assertAlmostEqual(labor_factor(600_000, 2), 1.20)
        self.assertAlmostEqual(labor_factor(1_000_000, 2), 1.20)

    def test_zero_factories_have_population_gdp_but_no_industry(self):
        state = StateEconomy(400_000, 0, person_value=AFRICA_PERSON_VALUE, is_core=False)
        self.assertEqual(state.utilization, 0.0)
        self.assertAlmostEqual(state.local_gdp_m, 6.0)
        self.assertAlmostEqual(state.captured_gdp_m, 1.5)

    def test_non_core_capture_scales_with_compliance(self):
        state = StateEconomy(200_000, 0, person_value=AFRICA_PERSON_VALUE, is_core=False)
        self.assertAlmostEqual(state.local_gdp_m, 3.0)
        self.assertAlmostEqual(state.captured_gdp_m, 0.75)
        self.assertAlmostEqual(non_core_capture(100, False), 0.50)
        self.assertAlmostEqual(StateEconomy(200_000, 0, person_value=15, compliance=100, is_core=False).captured_gdp_m, 1.5)

    def test_effective_factory_equivalents_include_productivity(self):
        state = StateEconomy(600_000, 2, person_value=15, industrial_productivity=0.25)
        self.assertAlmostEqual(state.effective_factories, 0.6)
        self.assertAlmostEqual(state.local_gdp_m, 9.0 + 2 * FACTORY_VALUE_M * 1.2 * 0.25)

    def test_country_factor_is_weighted_by_raw_factories(self):
        states = [StateEconomy(400_000, 2), StateEconomy(300_000, 2)]
        self.assertAlmostEqual(country_industrial_factor(states), 0.875)

    def test_colonial_industry_counts_capture_once_and_empty_country_is_neutral(self):
        colony = StateEconomy(600_000, 2, industrial_productivity=0.25, is_core=False)
        self.assertAlmostEqual(country_industrial_factor([colony]), 0.075)
        self.assertEqual(country_industrial_factor([]), 1.0)

    def test_actual_game_scripts_exist(self):
        root = Path(__file__).resolve().parents[1]
        self.assertTrue((root / 'common/scripted_effects/afc_economy_effects.txt').exists())


if __name__ == "__main__":
    unittest.main()
