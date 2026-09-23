import re
import struct
import unittest
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
COUNTRY_HISTORY = ROOT / "history/countries/ANT - Antarctica.txt"
COUNTRY_DEFINITION = ROOT / "common/countries/AFC_Antarctica.txt"
CHARACTERS = ROOT / "common/characters/ANT.txt"
COUNTRY_TAGS = ROOT / "common/country_tags/afc_antarctica.txt"
SHELL_SCRIPT = ROOT / "common/scripted_guis/afc_antarctica_shell.txt"
SHELL_GUI = ROOT / "interface/afc_antarctica_shell.gui"
SHELL_GFX = ROOT / "interface/afc_antarctica_shell.gfx"
SHELL_TEXTURE = ROOT / "gfx/interface/afc_antarctica_shell.tga"


def state_text(state_id):
    paths = sorted((ROOT / "history/states").glob(f"{state_id}-*.txt"))
    if len(paths) != 1:
        raise AssertionError(f"expected one state file for {state_id}, found {paths}")
    return paths[0].read_text(encoding="utf-8-sig")


class AntarcticaStartupTests(unittest.TestCase):
    def test_country_history_has_a_valid_startup_contract(self):
        history = COUNTRY_HISTORY.read_text(encoding="utf-8-sig")
        capital = re.search(r"(?m)^\s*capital\s*=\s*(\d+)\s*$", history)
        slots = re.search(r"(?m)^\s*set_research_slots\s*=\s*(\d+)\s*$", history)
        self.assertIsNotNone(capital)
        self.assertIsNotNone(slots)
        self.assertGreaterEqual(int(slots[1]), 1)
        for rule in (
            "can_not_declare_war = yes",
            "can_create_factions = no",
            "can_join_factions = no",
            "can_send_volunteers = no",
        ):
            self.assertIn(rule, history)

        capital_id = int(capital[1])
        capital_state = state_text(capital_id)
        self.assertRegex(capital_state, r"(?m)^\s*owner\s*=\s*ANT\s*$")
        self.assertRegex(capital_state, r"(?m)^\s*controller\s*=\s*ANT\s*$")
        provinces = re.search(r"provinces\s*=\s*\{([^}]+)", capital_state)
        self.assertIsNotNone(provinces)
        self.assertTrue(provinces[1].split())

        for path in sorted((ROOT / "history/states").glob("108[2-9]-*.txt")):
            text = path.read_text(encoding="utf-8-sig")
            self.assertRegex(text, r"(?m)^\s*owner\s*=\s*ANT\s*$", path.name)
            self.assertRegex(text, r"(?m)^\s*controller\s*=\s*ANT\s*$", path.name)

    def test_country_and_role_references_are_resolvable(self):
        self.assertIn('ANT = "countries/AFC_Antarctica.txt"', COUNTRY_TAGS.read_text(encoding="utf-8-sig"))
        self.assertIn("graphical_culture = western_european_gfx", COUNTRY_DEFINITION.read_text(encoding="utf-8-sig"))
        character = CHARACTERS.read_text(encoding="utf-8-sig")
        self.assertIn("ANT_antarctic_scientist", character)
        self.assertIn("GFX_portrait_ENG_james_chadwick", character)
        self.assertIn("scientist_trait_nuclear_specialist", character)
        self.assertIn("specialization_nuclear", character)

    def test_shell_gui_references_match_declared_assets(self):
        script = SHELL_SCRIPT.read_text(encoding="utf-8-sig")
        gui = SHELL_GUI.read_text(encoding="utf-8-sig")
        gfx = SHELL_GFX.read_text(encoding="utf-8-sig")
        self.assertIn("window_name = afc_antarctica_shell_view", script)
        self.assertIn('name = "afc_antarctica_shell_view"', gui)
        self.assertIn('quadTextureSprite = "GFX_afc_shell_block"', gui)
        self.assertIn('name = "GFX_afc_shell_block"', gfx)
        self.assertIn("afc_antarctica_shell.tga", gfx)
        data = SHELL_TEXTURE.read_bytes()
        self.assertEqual(data[2], 2)
        self.assertEqual(data[16], 32)
        width, height = struct.unpack_from("<HH", data, 12)
        self.assertEqual((width, height), (550, 1600))
        with Image.open(SHELL_TEXTURE) as image:
            self.assertEqual(image.size, (550, 1600))


if __name__ == "__main__":
    unittest.main()
