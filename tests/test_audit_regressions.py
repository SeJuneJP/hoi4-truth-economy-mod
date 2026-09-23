"""Regression checks derived from native GUI docs and captured engine errors."""
from pathlib import Path
import sys
import tempfile
import unittest

from test_colonial_scripts import parse, get
from economy_script_world import World

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import validate_hoi4


class AuditRegressions(unittest.TestCase):
    def test_economy_buttons_have_renderable_sprites_and_fonts(self):
        def walk(block):
            for key,_,value in block:
                if key=='buttonType':
                    entries=dict((k,v) for k,_,v in value)
                    self.assertTrue(entries.get('quadTextureSprite'),entries.get('name'))
                    self.assertTrue(entries.get('buttonFont'),entries.get('name'))
                if isinstance(value,list):walk(value)
        walk(parse(ROOT/'interface/afc_economy_hud.gui'))

    def test_antarctic_random_scientists_have_both_portrait_pools(self):
        path=ROOT/'portraits/afc_antarctica_portraits.txt'
        self.assertTrue(path.is_file(), 'New continent needs a native random portrait pool')
        continent=get(parse(path),'continent')
        self.assertEqual(get(continent,'name'),'antarctica')
        scientist=get(continent,'scientist')
        for gender in ('male','female'):
            self.assertGreaterEqual(len(get(scientist,gender)),4)

    def test_player_button_dispatch_opens_toggles_and_closes_rankings(self):
        gui = get(parse(ROOT / 'common/scripted_guis/afc_economy_hud.txt'), 'scripted_gui')
        window = get(gui, 'afc_economy_hud')
        handlers = dict((k, v) for k, _, v in get(window, 'effects'))
        self.assertIn('afc_economy_button_click', handlers)
        close = dict((k, v) for k, _, v in get(get(gui, 'afc_economy_rankings'), 'effects'))
        self.assertIn('afc_economy_rankings_close_click', close)
        w = World()
        c = w.country('ENG')
        w.effects['test_click'] = handlers['afc_economy_button_click']
        w.effects['test_close'] = close['afc_economy_rankings_close_click']
        w.call('test_click', c)
        self.assertIn('afc_econ_rankings_open', c.flags)
        w.call('test_click', c)
        self.assertNotIn('afc_econ_rankings_open', c.flags)
        w.call('test_click', c)
        w.call('test_close', c)
        self.assertNotIn('afc_econ_rankings_open', c.flags)

    def test_log_collection_preserves_multiline_errors_and_all_afc_modules(self):
        lines = [
            '[x][gamestate.cpp:2703]: MAP_ERROR:',
            'Naval strategic region Test is fractioned!',
            'The following provinces are separated: 41,249',
            "[x][rule.cpp:172]: unknown rule 'can_receive_volunteers' in ANT",
            '[x][mapbuildings.cpp:716]: location is not within specified state',
            '[x][event.cpp]: afc_can.1 failed',
        ]
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / 'logs').mkdir()
            (p / 'logs/error.log').write_text('\n'.join(lines), encoding='utf-8')
            actual = validate_hoi4.collect(p)['error_lines']
            self.assertEqual(actual, lines)

    def test_unobserved_or_terminated_session_never_passes(self):
        baseline = dict(isolation_verified=True, province_lines=['Loaded 13613 provinces'],
                        error_lines=[], exit_code=0, main_menu='not_verified',
                        script_parsing_complete='not_verified', termination_reason='exited')
        self.assertTrue(hasattr(validate_hoi4, 'validation_passed'))
        self.assertFalse(validate_hoi4.validation_passed(baseline))
        baseline.update(main_menu='verified', script_parsing_complete='verified')
        self.assertTrue(validate_hoi4.validation_passed(baseline))
        for reason in ('timeout', 'crashed', 'interrupted'):
            with self.subTest(reason=reason):
                self.assertFalse(validate_hoi4.validation_passed(dict(baseline, termination_reason=reason)))
        for update in ({'exit_code': 1}, {'failure': 'isolation failed'}, {'error_lines': ['error']}):
            self.assertFalse(validate_hoi4.validation_passed(dict(baseline, **update)))

    def test_ant_rules_exclude_engine_rejected_names(self):
        rejected = {'can_receive_volunteers', 'can_send_expeditionary_forces',
                    'can_receive_expeditionary_forces', 'can_send_lend_lease',
                    'can_receive_lend_lease', 'can_guarantee', 'can_be_guaranteed',
                    'can_call_allies', 'can_be_called_to_war'}
        rules = get(parse(ROOT / 'history/countries/ANT - Antarctica.txt'), 'set_rule')
        self.assertFalse({k for k, _, _ in rules} & rejected)
