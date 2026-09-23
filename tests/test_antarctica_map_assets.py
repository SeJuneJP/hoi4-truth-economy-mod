"""Validate the generated map rather than only the generator's own metadata."""
import json
from pathlib import Path
import re
import struct
import sys
import unittest

import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/.map-deps'))
from scipy import ndimage


class GeneratedAntarcticaMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads((ROOT/'docs/antarctica/map-manifest.json').read_text(encoding='utf8'))
        cls.game=Path(cls.manifest['source'])
        cls.records=cls.manifest['provinces']
        cls.rgb=np.array(Image.open(ROOT/'map/provinces.bmp'))
        cls.old_height=cls.manifest['original_size'][1]
        cls.height=cls.manifest['size'][1]
        rows=[r.split(';') for r in (ROOT/'map/definition.csv').read_text(encoding='utf-8-sig').splitlines()]
        cls.defs={int(r[0]):r for r in rows}
        packed=cls.rgb.astype(np.uint32)
        packed=packed[:,:,0]*65536+packed[:,:,1]*256+packed[:,:,2]
        lut=np.zeros(16777216,dtype=np.uint16)
        for r in rows:lut[int(r[1])*65536+int(r[2])*256+int(r[3])]=int(r[0])
        cls.ids=lut[packed]

    def test_every_original_raster_row_is_preserved(self):
        for filename in ('provinces.bmp','heightmap.bmp','terrain.bmp','rivers.bmp','cities.bmp','trees.bmp','world_normal.bmp'):
            with self.subTest(file=filename):
                old=Image.open(self.game/'map'/filename)
                new=Image.open(ROOT/'map'/filename)
                # Auxiliary rasters have their own resolution (normal map is
                # half height). Compare exactly the original image footprint.
                preserved_height=old.height
                self.assertEqual(new.crop((0,0,old.width,preserved_height)).tobytes(), old.crop((0,0,old.width,preserved_height)).tobytes())
                self.assertEqual(new.mode,old.mode)
                if old.mode=='P':self.assertEqual(old.getpalette(),new.getpalette())
        self.assertEqual(self.rgb.shape[:2],(self.height,5632))
        # Native pdxmapborders grid uses 256px cells. A partial final row
        # allocated 22*8 cells for 2240px but indexed cell 188 in the dump.
        self.assertEqual(self.height%256,0)
        self.assertEqual(self.rgb.shape[1]%256,0)

    def test_map_fits_engine_terrain_staging_buffer(self):
        self.assertLessEqual(self.rgb.shape[0]*self.rgb.shape[1]*4,50*1024*1024)

    def test_southern_map_frame_does_not_cover_antarctica(self):
        ambient = (ROOT/'map/ambient_object.txt').read_text(encoding='utf-8-sig')
        self.assertNotIn('frame_border_bottom_entity', ambient)
        self.assertIn('frame_border_entity_top', ambient)
        self.assertIn('ambient_water_entity', ambient)

    def test_all_new_ids_have_pixels_and_unique_colors(self):
        colors=[tuple(r[1:4]) for r in self.defs.values()]
        self.assertEqual(len(colors),len(set(colors)))
        actual=set(map(int,np.unique(self.ids[self.old_height:])))
        added={p['id'] for p in self.records}
        self.assertTrue(added <= actual)
        inherited=actual-added
        self.assertTrue(inherited <= set(map(int,self.ids[self.old_height-1])))
        self.assertEqual(set(map(int,np.unique(self.ids[self.old_height+1:]))),added)
        baseline=(self.game/'map/definition.csv').read_text(encoding='utf-8-sig').splitlines()
        self.assertEqual((ROOT/'map/definition.csv').read_text(encoding='utf-8-sig').splitlines()[:len(baseline)],baseline)
        for p in self.records:
            x,y=p['center']
            self.assertEqual(self.ids[y,x],p['id'])
            components,count=ndimage.label(self.ids[self.old_height:]==p['id'])
            self.assertEqual(count,1,f'disconnected province {p["id"]}')

    def test_states_have_shell_owner_and_ports_are_real_coastal_pixels(self):
        self.assertIn('antarctica', (ROOT/'map/continent.txt').read_text(encoding='utf8'))
        self.assertTrue(all(self.defs[p['id']][-1] == ('8' if p['land'] else '0') for p in self.records))
        assigned=[]
        for s in self.manifest['states']:
            path=next((ROOT/'history/states').glob(f'{s["id"]}-*.txt'))
            text=path.read_text(encoding='utf-8-sig')
            self.assertRegex(text,r'(?m)^\s*owner\s*=\s*ANT')
            self.assertRegex(text,r'(?m)^\s*controller\s*=\s*ANT')
            self.assertNotRegex(text,r'(?m)^\s*add_core_of\s*=')
            self.assertIn('manpower = 0',text)
            self.assertIn('set_state_flag = afc_antarctica_state',text)
            self.assertIn('state_category = afc_antarctic_colony',text)
            self.assertNotIn('naval_base =',text)
            self.assertTrue(s['ports'])
            ids=list(map(int,re.search(r'provinces\s*=\s*\{([^}]+)',text)[1].split()))
            assigned.extend(ids)
        self.assertEqual(sorted(assigned),sorted(p['id'] for p in self.records if p['land']))
        self.assertEqual(len(assigned),len(set(assigned)))
        for p in self.records:
            if not p['coastal']:continue
            x,y=p['port']['land'];sx,sy=p['port']['sea']
            self.assertEqual(self.ids[y,x],p['id'])
            self.assertEqual(self.ids[sy,sx],p['port']['sea_province'])
            self.assertEqual(self.defs[int(self.ids[sy,sx])][4],'sea')
            self.assertEqual(abs(x-sx)+abs(y-sy),1)

    def test_every_new_province_has_exactly_one_strategic_region(self):
        assigned=[]
        for path in (ROOT/'map/strategicregions').glob('*.txt'):
            ids=re.search(r'provinces\s*=\s*\{([^}]+)',path.read_text(encoding='utf-8-sig'))[1].split()
            assigned.extend(map(int,ids))
        self.assertEqual(sorted(assigned),sorted(p['id'] for p in self.records))
        self.assertEqual(len(assigned),len(set(assigned)))

    def test_every_coastal_province_has_a_naval_base_position(self):
        rows=[line.split(';') for line in (ROOT/'map/buildings.txt').read_text().splitlines()]
        ports={int(self.ids[int(self.height-float(row[4])),int(float(row[2]))]):row
               for row in rows if len(row)==7 and row[1]=='naval_base_spawn'
               and int(row[0]) >= self.manifest['first_state']}
        for p in self.records:
            if not p['coastal']:continue
            self.assertIn(p['id'],ports)
            row=ports[p['id']]
            self.assertEqual(int(row[0]),p['state'])
            self.assertEqual(int(row[6]),p['port']['sea_province'])
            self.assertEqual([float(row[2])-0.5,self.height-float(row[4])-0.5],p['port']['land'])

    def test_new_sea_reaches_original_ocean_without_land_bridges(self):
        sea_ids=[ident for ident,row in self.defs.items() if row[4]=='sea']
        sea=np.isin(self.ids[self.old_height:],sea_ids)
        components,count=ndimage.label(sea)
        # Horizontal wrapping is an engine feature; all components should also
        # reach the northern seam directly on this particular approved layout.
        self.assertEqual(set(np.unique(components))-{0},set(np.unique(components[0]))-{0})
        self.assertGreater(np.count_nonzero(sea[0]), int(sea.shape[1] * 0.8))
        self.assertGreater(np.count_nonzero(~sea[-1]),3000)

    def test_no_new_four_way_province_crossings(self):
        # Include the old/new boundary, not only the generated interior.
        ids=self.ids[self.old_height-1:]
        ids=np.concatenate((ids, ids[:,:1]), axis=1)
        a,b,c,d=ids[:-1,:-1],ids[:-1,1:],ids[1:,:-1],ids[1:,1:]
        bad=(a!=b)&(a!=c)&(a!=d)&(b!=c)&(b!=d)&(c!=d)
        self.assertEqual(int(bad.sum()),0)

    def test_state_ids_follow_vanilla_without_gaps(self):
        self.assertEqual([s['id'] for s in self.manifest['states']], list(range(1082,1090)))

    def test_each_new_naval_region_is_connected(self):
        for region in sorted({p['region'] for p in self.records if not p['land']}):
            provinces=[p['id'] for p in self.records if p['region']==region]
            _,count=ndimage.label(np.isin(self.ids[self.old_height:],provinces))
            self.assertEqual(count,1,f'fractioned naval region {region}')

    def test_indexed_bmp_header_preserves_palette_counts(self):
        for filename in ('rivers.bmp', 'terrain.bmp', 'cities.bmp', 'heightmap.bmp', 'trees.bmp'):
            old=(self.game/'map'/filename).read_bytes()
            new=(ROOT/'map'/filename).read_bytes()
            self.assertEqual(old[46:54],new[46:54],filename)

    def test_world_coordinates_move_once_and_sentinels_survive(self):
        delta=self.manifest['coordinate_shift']
        for name,col in (('buildings.txt',4),('unitstacks.txt',4),('weatherpositions.txt',3)):
            old=(self.game/'map'/name).read_text(encoding='utf-8-sig').splitlines()
            new=(ROOT/'map'/name).read_text(encoding='utf-8-sig').splitlines()
            for a,b in zip(old,new):
                aa=a.split(';');bb=b.split(';')
                if not aa[0].isdigit():continue
                self.assertAlmostEqual(float(bb[col])-float(aa[col]),delta,places=4)
                self.assertEqual(aa[:col]+aa[col+1:],bb[:col]+bb[col+1:])
        old=(self.game/'map/adjacencies.csv').read_text(encoding='utf-8-sig').splitlines()[1:]
        new=(ROOT/'map/adjacencies.csv').read_text(encoding='utf-8-sig').splitlines()[1:]
        for a,b in zip(old,new):
            aa=a.split(';');bb=b.split(';')
            if not aa[0].isdigit():
                continue
            for col in (5,7):
                if float(aa[col])==-1:self.assertEqual(bb[col],'-1')
                else:self.assertEqual(float(bb[col])-float(aa[col]),delta)

    def test_water_dds_retain_engine_compressed_format(self):
        for name in ('colormap_water_0.dds','colormap_water_1.dds','colormap_water_2.dds','fow_rgb_waterspec_a.dds'):
            data=(ROOT/'map/terrain'/name).read_bytes()
            self.assertEqual(data[:4],b'DDS ')
            self.assertEqual(data[84:88],b'DXT5')
            h,w=struct.unpack('<2I',data[12:20])
            self.assertEqual(h,w*self.height//self.manifest['size'][0])
            self.assertEqual(len(data),128+((w+3)//4)*((h+3)//4)*16)
            self.assertEqual(struct.unpack('<I',data[8:12])[0],0x81007)
            self.assertEqual(struct.unpack('<I',data[108:112])[0],0x1000)
            with Image.open(ROOT/'map/terrain'/name) as texture:
                texture.load()
                self.assertEqual(texture.size,(w,h))


if __name__=='__main__':unittest.main()
