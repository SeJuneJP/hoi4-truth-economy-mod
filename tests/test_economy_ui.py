from pathlib import Path
import re, unittest
import struct
from test_colonial_scripts import parse, get
ROOT=Path(__file__).resolve().parents[1]
class EconomyUiTests(unittest.TestCase):
    def test_click_panel_is_independent_and_hides_internal_effect_tooltips(self):
        gui=get(parse(ROOT/'common/scripted_guis/afc_economy_hud.txt'),'scripted_gui')
        panel=get(gui,'afc_economy_rankings')
        self.assertNotIn('parent_window_token',{k for k,_,_ in panel})
        for window,button in [('afc_economy_hud','afc_economy_button_click'),
                              ('afc_economy_rankings','afc_economy_rankings_close_click')]:
            click=get(get(get(gui,window),'effects'),button)
            self.assertEqual([k for k,_,_ in click],['hidden_effect'])

    def test_antarctica_shell_texture_is_engine_safe_tga(self):
        data = (ROOT/'gfx/interface/afc_antarctica_shell.tga').read_bytes()
        self.assertEqual(data[2], 2)
        self.assertEqual(data[16], 32)
        self.assertEqual(data[17] & 0x0F, 8)
        width, height = struct.unpack_from('<HH', data, 12)
        self.assertEqual((width, height), (550, 1600))
        self.assertGreaterEqual(len(data), 18 + width * height * 4)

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
        self.assertIn('GFX_button_94x31',gui)
        self.assertIn('has_country_flag = afc_econ_rankings_open',script)

    def test_economy_decisions_are_retired(self):
        decisions=(ROOT/'common/decisions/afc_economy_decisions.txt').read_text()
        self.assertNotIn('afc_economy_state_report',decisions)
        self.assertNotIn('afc_economy_refresh',decisions)
        self.assertNotIn('afc_economy_country_report',decisions)

    def test_global_ranking_has_country_population_and_gdp_columns(self):
        for lang in ('english','simp_chinese'):
            text='\n'.join(p.read_text(encoding='utf-8-sig') for p in (ROOT/'localisation'/lang).glob('*.yml'))
            self.assertIn('afc_economy_global_ranking',text)
        effects=(ROOT/'common/scripted_effects/afc_economy_effects.txt').read_text()
        self.assertIn('afc_economy_toggle_rankings',effects)

    def test_state_card_binds_selected_state_and_reads_its_own_values(self):
        guis=get(parse(ROOT/'common/scripted_guis/afc_economy_hud.txt'),'scripted_gui')
        card=get(guis,'afc_economy_state_view')
        self.assertEqual(get(card,'context_type'),'selected_state_context')
        self.assertEqual(get(card,'parent_window_token'),'selected_state_view')
        for lang in ('english','simp_chinese'):
            text=(ROOT/f'localisation/{lang}/afc_economy_l_{lang}.yml').read_text(encoding='utf-8-sig')
            value=next(line for line in text.splitlines() if line.startswith(' afc_economy_state_view_values:'))
            self.assertNotIn('FROM.',value)
            self.assertIn('[AfcLocalGDP]',value)
            self.assertIn('[?afc_econ_input_population_m',value)
            for removed in ('effective_factories','captured_gdp','productivity','capture|'):
                self.assertNotIn(removed,value)
            self.assertIn('afc_economy_warning:0',text)
        self.assertNotIn('afc_economy_dashboard', (ROOT/'common/decisions/categories/afc_economy_categories.txt').read_text())

    def test_m_b_selection_uses_actual_scripted_localisation_threshold(self):
        from economy_script_world import World
        from decimal import Decimal
        definitions=parse(ROOT/'common/scripted_localisation/afc_economy.txt')
        w=World();c=w.country('USA')
        for name,var,prefix in [('AfcGDP','afc_econ_captured_gdp_usd_m','afc_econ_gdp'),
                                ('AfcLocalGDP','afc_econ_local_gdp_usd_m','afc_econ_local')]:
            definition=next(v for k,_,v in definitions if get(v,'name')==name)
            for value,unit in [(0,'m'),(85,'m'),(999,'m'),(1000,'b'),(1250,'b')]:
                c.values[var]=Decimal(value)
                selected=next(get(v,'localization_key') for k,_,v in definition
                              if k=='text' and w.conditions(next((b for a,_,b in v if a=='trigger'),[]),[c]))
                self.assertEqual(selected,prefix+'_'+unit)
        for lang in ('english','simp_chinese'):
            text=(ROOT/f'localisation/{lang}/afc_economy_l_{lang}.yml').read_text(encoding='utf-8-sig')
            rank=next(line for line in text.splitlines() if line.startswith(' afc_economy_column_rank:'))
            self.assertIn(r'\n1\n2\n3\n4\n5\n6\n7\n8\n9\n10',rank)
            for i in range(1,11):
                self.assertIn(f'[afc_econ_top_{i}.GetName]',text)
                self.assertIn(f'[afc_econ_top_{i}.AfcGDP]',text)
                self.assertIn(f'[?afc_econ_top_{i}.afc_econ_population_m|0]M',text)

    def test_economy_backgrounds_match_window_dimensions(self):
        for name,size in [('afc_economy_background',(500,330)),('afc_economy_state_background',(260,96))]:
            data=(ROOT/f'gfx/interface/{name}.tga').read_bytes()
            self.assertEqual(struct.unpack_from('<HH',data,12),size)
            self.assertEqual(len(data),18+size[0]*size[1]*4)
