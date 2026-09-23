"""Independent vanilla baseline checks; do not trust generator manifest geometry."""
from pathlib import Path
import unittest
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('D:/SteamLibrary/steamapps/common/Hearts of Iron IV')

class WorldPreservation(unittest.TestCase):
    def test_complete_original_province_raster_survives(self):
        old = np.asarray(Image.open(GAME/'map/provinces.bmp'))
        new = np.asarray(Image.open(ROOT/'map/provinces.bmp'))
        self.assertGreaterEqual(new.shape[0], old.shape[0])
        self.assertTrue(np.array_equal(new[:old.shape[0]], old),
                        'Original world pixels were overwritten or moved')

    def test_original_object_coordinates_follow_actual_canvas_extension(self):
        with Image.open(GAME/'map/provinces.bmp') as image:
            old_height = image.height
        with Image.open(ROOT/'map/provinces.bmp') as image:
            new_height = image.height
        for filename, column in [('buildings.txt',4), ('unitstacks.txt',4), ('weatherpositions.txt',3)]:
            original = (GAME/'map'/filename).read_text(encoding='utf-8-sig').splitlines()
            actual = (ROOT/'map'/filename).read_text(encoding='utf-8-sig').splitlines()
            self.assertGreaterEqual(len(actual),len(original))
            for index, (before,after) in enumerate(zip(original,actual)):
                a,b=before.split(';'),after.split(';')
                if a[0].lstrip('-').isdigit():
                    self.assertAlmostEqual(float(b[column])-float(a[column]),new_height-old_height,
                                           places=2,msg=f'{filename}:{index+1}')
