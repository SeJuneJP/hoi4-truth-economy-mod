import unittest
from decimal import Decimal
from economy_script_world import World

class ExpansionTests(unittest.TestCase):
    def make(self):
        w=World();c=w.country('JAP');s=w.state(c,pop=4000000,c=10)
        w.call('afc_econ_refresh_country',c)
        return w,c,s

    def test_initialization_never_awards_a_boom(self):
        w,c,s=self.make()
        self.assertEqual(c.values.get('afc_econ_expansion_days',0),0)
        self.assertEqual(c.values.get('afc_econ_efficiency_gain',0),0)

    def test_new_factories_award_growth_then_takeoff_without_refresh_stacking(self):
        w,c,s=self.make()
        s.values['building_level@industrial_complex']+=3
        s.values['non_damaged_building_level@industrial_complex']+=3
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values.get('afc_econ_expansion_level',0),1)
        self.assertEqual(c.values.get('afc_econ_expansion_days',0),90)
        self.assertEqual(c.values.get('afc_econ_efficiency_gain',0),Decimal('.1'))
        w.call('afc_econ_daily_tick',c)
        for _ in range(5):w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_expansion_days'],89)
        s.values['building_level@industrial_complex']+=7
        s.values['non_damaged_building_level@industrial_complex']+=7
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values['afc_econ_expansion_level'],2)
        self.assertEqual(c.values['afc_econ_expansion_days'],180)

    def test_noncore_strict_majority_is_bubble_and_core_conversion_clears_it(self):
        w,c,s=self.make();colony=w.state(c,c=10,pop=4000000,core=False)
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values.get('afc_econ_bubble',0),0)
        colony.values['building_level@industrial_complex']+=1
        colony.values['non_damaged_building_level@industrial_complex']+=1
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values.get('afc_econ_bubble',0),1)
        self.assertGreater(c.values.get('afc_econ_efficiency_gain',0),0)
        self.assertLess(c.values['afc_econ_stability_modifier'],0)
        colony.cores.add(c)
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values.get('afc_econ_bubble',0),0)

    def test_annexation_gdp_increase_can_award_growth_without_new_factories(self):
        w,c,s=self.make();other=w.country('CHI');territory=w.state(other,c=0,pop=50000000)
        territory.controller=c;territory.cores.add(c);c.flags.add('afc_econ_dirty')
        w.call('afc_econ_refresh_country',c)
        self.assertGreater(c.values.get('afc_econ_expansion_days',0),0)

    def test_expiry_removes_efficiency_and_damage_repair_is_not_expansion(self):
        w,c,s=self.make()
        s.values['non_damaged_building_level@industrial_complex']=Decimal(1)
        w.call('afc_econ_refresh_country',c)
        s.values['non_damaged_building_level@industrial_complex']=Decimal(10)
        w.call('afc_econ_refresh_country',c)
        self.assertEqual(c.values.get('afc_econ_expansion_days',0),0)
        s.values['building_level@industrial_complex']+=3
        w.call('afc_econ_refresh_country',c)
        for _ in range(90):w.call('afc_econ_daily_tick',c)
        self.assertEqual(c.values['afc_econ_expansion_days'],0)
        self.assertEqual(c.values['afc_econ_efficiency_gain'],0)
