"""Map invariants; engine loading is a separate integration check."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MapTransformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('antarctica_map', ROOT/'tools/build_antarctica_map.py')
        cls.builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.builder)

    def test_position_shift_preserves_ids_height_and_rotation(self):
        original = '1;naval_base;2946.00;11.63;1364.00;0.45;3838\n'
        got = self.builder.shift_delimited(original, (4,), 192)
        self.assertEqual(got, '1;naval_base;2946.00;11.63;1556.00;0.45;3838\n')

    def test_strait_sentinels_are_not_coordinates(self):
        original = 'From;To;Type;Through;start_x;start_y;stop_x;stop_y;name;Comment\n1;2;sea;3;-1;-1;-1;-1;;Auto\n4;5;sea;6;100;200;300;400;;Explicit\n'
        got = self.builder.shift_delimited(original, (5,7), 192, sentinel=True)
        self.assertIn('1;2;sea;3;-1;-1;-1;-1;;Auto', got)
        self.assertIn('4;5;sea;6;100;392.00;300;592.00;;Explicit', got)

    def test_extended_indexed_raster_keeps_palette_and_old_pixels(self):
        from PIL import Image
        source = Image.new('P',(8,4),3)
        source.putpalette([n%256 for n in range(768)])
        output = self.builder.extend_image(source,8,15)
        self.assertEqual(output.crop((0,0,8,4)).tobytes(),source.tobytes())
        self.assertEqual(output.getpalette(),source.getpalette())
        self.assertEqual(output.getpixel((3,7)),15)

    def test_ids_are_allocated_after_existing_not_counted(self):
        self.assertEqual(self.builder.next_id(['id = 3','id=101','id = 22']),102)
        self.assertEqual(self.builder.next_id(['state={ id=1081 history={ set_province_name={id=9999} } # id=11564\n}']),1082)

    def test_approved_coast_is_below_original_map_and_clipped(self):
        import numpy as np
        mask = self.builder.antarctic_mask(ROOT/'docs/antarctica-natural-earth.geojson',5632,1856,2048)
        self.assertEqual(mask.shape,(192,5632))
        self.assertGreater(np.count_nonzero(mask[:150]), 0)
        self.assertGreater(np.count_nonzero(mask[-1]),3000)
        self.assertTrue(mask.any())


if __name__ == '__main__':
    unittest.main()
