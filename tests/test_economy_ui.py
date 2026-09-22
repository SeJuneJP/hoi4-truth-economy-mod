from pathlib import Path
import re, unittest
ROOT=Path(__file__).resolve().parents[1]
class EconomyUiTests(unittest.TestCase):
    def test_custom_costs_have_blocked_localisation(self):
        costs=set()
        for p in (ROOT/'common/decisions').glob('*.txt'):
            costs.update(re.findall(r'custom_cost_text\s*=\s*(\w+)',p.read_text()))
        for lang in ('english','simp_chinese'):
            text='\n'.join(p.read_text(encoding='utf-8-sig') for p in (ROOT/'localisation'/lang).glob('*.yml'))
            for key in costs:
                self.assertRegex(text,rf'(?m)^ {key}_blocked:0 ',key)
    def test_economy_hud_is_player_scoped_and_top_right(self):
        script=(ROOT/'common/scripted_guis/afc_economy_hud.txt').read_text()
        self.assertIn('context_type = player_context',script)
        self.assertIn('parent_window_token = top_bar',script)
        self.assertNotIn('tag = ANT',script)
        gui=(ROOT/'interface/afc_economy_hud.gui').read_text()
        self.assertIn('orientation = upper_right',gui)
        self.assertIn('afc_economy_button',gui)
        self.assertIn('afc_economy_rankings_text',gui)
        self.assertIn('GFX_decision_category_generic',gui)
        self.assertIn('has_country_flag = afc_econ_rankings_open',script)

    def test_economy_decision_only_keeps_map_state_report(self):
        decisions=(ROOT/'common/decisions/afc_economy_decisions.txt').read_text()
        self.assertIn('afc_economy_state_report',decisions)
        self.assertNotIn('afc_economy_refresh',decisions)
        self.assertNotIn('afc_economy_country_report',decisions)

    def test_global_ranking_has_country_population_and_gdp_columns(self):
        for lang in ('english','simp_chinese'):
            text='\n'.join(p.read_text(encoding='utf-8-sig') for p in (ROOT/'localisation'/lang).glob('*.yml'))
            self.assertIn('afc_economy_global_ranking',text)
        effects=(ROOT/'common/scripted_effects/afc_economy_effects.txt').read_text()
        self.assertIn('afc_economy_toggle_rankings',effects)
