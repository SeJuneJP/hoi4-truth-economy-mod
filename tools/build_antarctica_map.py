"""Rebuild the approved southern extension from a locally installed HOI4 map.

Only the mod directory is written. Original raster rows and province IDs are
preserved; bottom-origin object coordinates move by the added height.
Natural Earth 1:110m public-domain coastline, clipped near 78 degrees south.
"""
import argparse
import hashlib
import json
import re
import sys
import struct
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / '.map-deps'))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
WIDTH, VANILLA_HEIGHT, OLD_HEIGHT, HEIGHT = 5632, 2048, 2048, 2304
TEXTURE_BUFFER_BYTES = 50 * 1024 * 1024
NAMES = [
    ('ross_west', '罗斯海西岸', 'Western Ross Coast'),
    ('marie_byrd', '玛丽·伯德地', 'Marie Byrd Land'),
    ('ellsworth', '埃尔斯沃思地与南极半岛', 'Ellsworth Land and Antarctic Peninsula'),
    ('weddell', '威德尔海岸', 'Weddell Coast'),
    ('queen_maud', '毛德皇后地', 'Queen Maud Land'),
    ('enderby', '恩德比地与麦克罗伯逊地', 'Enderby and Mac Robertson Land'),
    ('wilkes', '威尔克斯地', 'Wilkes Land'),
    ('victoria', '维多利亚地', 'Victoria Land'),
]


def extend_vanilla_dxt5(source_path, path, new_height):
    """Extend a vanilla DXT5 base level by repeating its final water row.

    This preserves the engine's compressed block format and avoids introducing
    a slow, low-quality software compressor into the normal map build.
    """
    data=bytearray(source_path.read_bytes())
    old_h, width = struct.unpack('<2I', data[12:20])
    old_blocks=((old_h+3)//4); block_row=(width//4)*16
    base_size=old_blocks*block_row
    payload=bytes(data[128:128+base_size])
    rows=(new_height+3)//4
    payload += payload[-block_row:] * (rows-old_blocks)
    data[12:20]=struct.pack('<2I',new_height,width)
    data[20:24]=struct.pack('<I',len(payload))
    data[8:12]=struct.pack('<I',0x81007) # CAPS | HEIGHT | WIDTH | PIXELFORMAT | LINEARSIZE
    data[28:32]=struct.pack('<I',0) # Single base level, no mipmap flags/caps.
    data[108:112]=struct.pack('<I',0x1000)
    path.write_bytes(bytes(data[:128])+payload)


def write(path, text, bom=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8-sig' if bom else 'utf-8')


def next_id(texts):
    ids = []
    for text in texts:
        text = re.sub(r'"(?:\\.|[^"\\])*"|#[^\n]*', lambda m: '' if m[0].startswith('#') else m[0], text)
        tokens = re.findall(r'"(?:\\.|[^"\\])*"|[{}=]|[^\s{}=]+', text)
        target_depth = 1 if tokens[:3] in (['state', '=', '{'], ['strategic_region', '=', '{']) else 0
        depth = 0
        for i, token in enumerate(tokens):
            if token == '{': depth += 1
            elif token == '}': depth -= 1
            elif token == 'id' and depth == target_depth and tokens[i+1:i+2] == ['=']:
                ids.append(int(tokens[i+2]))
    return max(ids) + 1


def save_bmp(image, source_path, target_path):
    image.save(target_path)
    source = source_path.read_bytes()
    data = bytearray(target_path.read_bytes())
    # Pillow writes explicit palette counts; Clausewitz expects vanilla's zero
    # counts (the full default palette). Preserve resolution metadata as well.
    data[38:54] = source[38:54]
    target_path.write_bytes(data)


def shift_delimited(text, columns, amount, sentinel=False):
    rows = []
    for row in text.splitlines():
        fields = row.split(';')
        if fields and fields[0].lstrip('-').isdigit():
            for col in columns:
                value = float(fields[col])
                if not sentinel or value != -1:
                    fields[col] = f'{value + amount:.2f}'
        rows.append(';'.join(fields))
    return '\n'.join(rows) + '\n'


def remove_southern_frame(text):
    """Remove the vanilla scenery that would occlude the southern extension."""
    tokens = list(re.finditer(r'"(?:\\.|[^"\\])*"|#[^\n]*|[{}=]|[^\s{}=#]+', text))
    tokens = [t for t in tokens if not t[0].startswith('#')]
    depth = 0
    spans = []
    for i, token in enumerate(tokens):
        if token[0] == '{':
            if depth == 0:
                start = tokens[i-2].start()
                remove = False
            depth += 1
        elif token[0] == '}':
            depth -= 1
            if depth == 0 and remove:
                spans.append((start, token.end()))
        elif depth == 1 and token[0] == 'type':
            if [t[0] for t in tokens[i+1:i+3]] == ['=', '"frame_border_bottom_entity"']:
                remove = True
    for start, end in reversed(spans):
        text = text[:start] + text[end:]
    return text


def extend_image(source, height, fill):
    output = Image.new(source.mode, (source.width, height), fill)
    if source.mode == 'P':
        output.putpalette(source.getpalette())
    output.paste(source, (0, 0))
    return output


def antarctic_mask(path, width, old_height, height):
    feature = next(f for f in json.loads(path.read_text(encoding='utf8'))['features']
                   if f['properties'].get('ADMIN') == 'Antarctica')
    im = Image.new('L', (width, height-old_height))
    draw = ImageDraw.Draw(im)
    for polygon in feature['geometry']['coordinates']:
        for i, ring in enumerate(polygon):
            pts = [((lon+180)/360*width, ((535+(-lat-60)*9)*width/1400-1856)*(height-old_height)/768)
                   for lon, lat in ring]
            draw.polygon(pts, fill=255 if i == 0 else 0)
    mask = np.asarray(im) > 0
    components, _ = ndimage.label(mask)
    sizes = np.bincount(components.ravel())
    # Omit sub-pixel-scale islets; don't invent disconnected micro provinces.
    mask[sizes[components] < 24] = False
    # Fill enclosed raster pinholes, not open bays such as the Ross/Weddell seas.
    return ndimage.binary_fill_holes(mask)


def province_partition(mask):
    """Staggered cells, split at coasts and disconnected components."""
    h, w = mask.shape
    labels = np.zeros((h,w), dtype=np.int32)
    serial = 0
    meta = {}
    for col in range(32):
        x0, x1 = col*w//32, (col+1)*w//32
        cuts = sorted(set([0,h] + [round(y*h/768) for y in range(145+(col%2)*80,768,180)]))
        for y0,y1 in zip(cuts,cuts[1:]):
            for is_land in (False,True):
                parts, count = ndimage.label(mask[y0:y1,x0:x1] == is_land)
                for part in range(1,count+1):
                    serial += 1
                    labels[y0:y1,x0:x1][parts == part] = serial
                    # The clipped Natural Earth polygon begins after the
                    # western wrap seam. Spread the 31 populated columns
                    # across all eight generated states so the first state
                    # still receives a land province at the 2048-height cut.
                    sector=min(7, max(0, (col-6)*8//26))
                    meta[serial] = {'land':is_land, 'sector':sector}
    # Merge very small boundary fragments only with a touching same-type neighbor
    # in the same state/sea sector. Detached real islands retain their own ID.
    for ident in list(meta):
        area = labels == ident
        if np.count_nonzero(area) >= 32:
            continue
        neighbors, counts = np.unique(labels[ndimage.binary_dilation(area) & ~area],return_counts=True)
        choices = [(int(count),int(n)) for n,count in zip(neighbors,counts)
                   if n in meta and meta[n]['land'] == meta[ident]['land']]
        if choices:
            labels[area] = max(choices)[1]
            del meta[ident]
    # Four-province pixel corners confuse Clausewitz. Move only a pixel within
    # the same terrain/state; never modify vanilla rows or the real coastline.
    for _ in range(12):
        wrapped=np.concatenate((labels,labels[:,:1]),axis=1)
        a,b,c,d = wrapped[:-1,:-1],wrapped[:-1,1:],wrapped[1:,:-1],wrapped[1:,1:]
        bad=(a!=b)&(a!=c)&(a!=d)&(b!=c)&(b!=d)&(c!=d)
        ys,xs=np.where(bad)
        if not len(xs):
            break
        for y,x in zip(ys,xs):
            cells=[(y,x),(y,(x+1)%w),(y+1,x),(y+1,(x+1)%w)]
            fixed=False
            for p,q in ((3,2),(3,1),(0,1),(0,2)):
                if meta[int(labels[cells[p]])] == meta[int(labels[cells[q]])]:
                    labels[cells[p]]=labels[cells[q]]
                    fixed=True
                    break
            if not fixed:
                # At a state/coast intersection, bend the state boundary one
                # pixel instead. Both pixels must still be land or both sea.
                for p,q in ((3,2),(3,1),(0,1),(0,2)):
                    if meta[int(labels[cells[p]])]['land'] == meta[int(labels[cells[q]])]['land']:
                        labels[cells[p]]=labels[cells[q]]
                        fixed=True
                        break
            if not fixed:
                raise ValueError(f'Unresolvable four-way corner at {(int(x),int(y))}')
    # Coastal inlets can leave a naval sector in disconnected pieces. Keep
    # province geometry and IDs, but assign each detached piece to a touching
    # naval sector. All its provinces remain sea provinces.
    for _ in range(8):
        changed=False
        for sector in range(8):
            ids=[ident for ident,m in meta.items() if not m['land'] and m['sector']==sector]
            pieces,count=ndimage.label(np.isin(labels,ids))
            if count<=1:continue
            sizes=np.bincount(pieces.ravel());sizes[0]=0
            main=int(sizes.argmax())
            for part in range(1,count+1):
                if part==main:continue
                area=pieces==part
                neighbors,contacts=np.unique(labels[ndimage.binary_dilation(area)&~area],return_counts=True)
                choices=[(int(n),int(i)) for i,n in zip(neighbors,contacts)
                         if not meta[int(i)]['land'] and meta[int(i)]['sector']!=sector]
                if not choices:raise ValueError(f'Isolated sea basin in sector {sector}')
                target=meta[max(choices)[1]]['sector']
                for ident in np.unique(labels[area]):meta[int(ident)]['sector']=target
                changed=True
        if not changed:break
    else:
        raise ValueError('Could not make naval sectors connected')
    return labels,meta


def choose_point(area):
    """Pick an interior pixel, rather than a centroid that could fall offshore."""
    ys,xs=np.where(area)
    x0,x1=int(xs.min()),int(xs.max())+1
    y0,y1=int(ys.min()),int(ys.max())+1
    dist=ndimage.distance_transform_edt(np.pad(area[y0:y1,x0:x1],1))[1:-1,1:-1]
    y,x=np.unravel_index(np.argmax(dist),dist.shape)
    return int(x)+x0,int(y)+y0


def region_text(ident,key,provinces,sea=False):
    periods=[]
    for month,last in enumerate((30,27,30,29,30,29,30,30,29,30,29,30)):
        cold=3 <= month <= 8
        low,high=(-35,-15) if cold else (-15,-2)
        periods.append(f'''  period = {{
   between = {{ 0.{month} {last}.{month} }}
   temperature = {{ {low} {high} }}
   no_phenomenon = 0.6 rain_light = 0.0 rain_heavy = 0.0
   snow = 0.3 blizzard = 0.1 arctic_water = {0.2 if sea else 0.0}
   mud = 0.0 sandstorm = 0.0 min_snow_level = {0 if sea else 1}
  }}''')
    return (f'strategic_region = {{\n id = {ident}\n name = "{key}"\n'
            f' provinces = {{ {" ".join(map(str,provinces))} }}\n'
            + (' naval_terrain = ocean\n' if sea else '')
            + ' weather = {\n'+'\n'.join(periods)+'\n }\n}\n')


def build(game, output=ROOT):
    if WIDTH % 256 or HEIGHT % 256:
        raise ValueError('Map dimensions must align to the native 256px border grid')
    if WIDTH * HEIGHT * 4 > TEXTURE_BUFFER_BYTES:
        raise ValueError('Map exceeds HOI4 1.19.3 50 MiB terrain staging buffer')
    src=game/'map'
    dest=output/'map'
    dest.mkdir(parents=True,exist_ok=True)
    original=Image.open(src/'provinces.bmp')
    if original.size != (WIDTH,VANILLA_HEIGHT):
        raise ValueError(f'Expected vanilla 5632x2048, found {original.size}; refusing incompatible baseline')
    shift=HEIGHT-OLD_HEIGHT
    definitions=(src/'definition.csv').read_text(encoding='utf-8-sig')
    rows=[line.split(';') for line in definitions.splitlines() if line.strip()]
    first=max(int(row[0]) for row in rows)+1
    used={tuple(map(int,row[1:4])) for row in rows}
    mask=antarctic_mask(ROOT/'docs/antarctica-natural-earth.geojson',WIDTH,OLD_HEIGHT,HEIGHT)
    labels,metadata=province_partition(mask)
    first_state=next_id(p.read_text(encoding='utf-8-sig') for p in (game/'history/states').glob('*.txt'))
    first_region=next_id(p.read_text(encoding='utf-8-sig') for p in (src/'strategicregions').glob('*.txt'))
    mapping={ident:first+i for i,ident in enumerate(sorted(metadata))}
    colours={}
    rng=np.random.default_rng(20260921)
    for ident in metadata:
        while True:
            color=tuple(map(int,rng.integers(16,240,3)))
            if color not in used:
                used.add(color); colours[ident]=color; break
    band=np.zeros((*mask.shape,3),dtype=np.uint8)
    records=[]
    height_band=np.where(mask,96+np.minimum(ndimage.distance_transform_edt(mask)*0.16,20),89).astype('uint8')
    for ident,meta in metadata.items():
        area=labels==ident
        band[area]=colours[ident]
        x,y=choose_point(area)
        coastal=meta['land'] and bool((ndimage.binary_dilation(area)&~mask).any())
        record=dict(id=mapping[ident],rgb=list(colours[ident]),**meta,coastal=coastal,
                    center=[x,OLD_HEIGHT+y],pixels=int(area.sum()))
        if coastal:
            shore=area & ndimage.binary_dilation(~mask)
            sy,sx=np.where(shore)
            # Prefer a substantial shoreline away from province corners.
            pick=int(np.argmin((sx-x)**2+(sy-y)**2))
            px,py=int(sx[pick]),int(sy[pick])
            for dx,dy in ((0,-1),(-1,0),(1,0),(0,1)):
                xx,yy=px+dx,py+dy
                if 0<=xx<WIDTH and 0<=yy<shift and not mask[yy,xx]:
                    record['port']={'land':[px,OLD_HEIGHT+py],'sea':[xx,OLD_HEIGHT+yy],
                                    'sea_province':mapping[int(labels[yy,xx])]}
                    break
            if 'port' not in record:
                raise ValueError(f'No four-connected sea neighbor for {record["id"]}')
        records.append(record)
    output_provinces=extend_image(original,HEIGHT,(0,0,0))
    output_provinces.paste(Image.fromarray(band),(0,OLD_HEIGHT))
    # Resolve seam X crossings in newly added pixels only. Never overwrite
    # original world pixels or span the globe with a single sea province.
    raster=np.asarray(output_provinces).copy()
    for x in range(WIDTH):
        right=(x+1)%WIDTH
        square=[tuple(raster[y,xx]) for y in (OLD_HEIGHT-1,OLD_HEIGHT) for xx in (x,right)]
        if len(set(square))==4:
            raster[OLD_HEIGHT,x]=raster[OLD_HEIGHT-1,x]
    output_provinces=Image.fromarray(raster)
    output_provinces.save(dest/'provinces.bmp')
    extra=[]
    for p in records:
        # Province definitions use 0 for sea and the game's 1-based continent IDs.
        extra.append(f'{p["id"]};'+ ';'.join(map(str,p['rgb']))+f';{"land" if p["land"] else "sea"};{str(p["coastal"]).lower()};{"plains" if p["land"] else "ocean"};{8 if p["land"] else 0}')
    write(dest/'definition.csv',definitions.rstrip()+'\n'+'\n'.join(extra)+'\n')
    continents=(src/'continent.txt').read_text(encoding='utf-8-sig')
    if 'antarctica' in continents:
        raise ValueError('Baseline already has Antarctica')
    write(dest/'continent.txt',continents.replace('}', '\tantarctica\n}',1))

    for filename,fill in (('heightmap.bmp',89),('terrain.bmp',15),('rivers.bmp',254),('cities.bmp',15)):
        original=Image.open(src/filename)
        extended=extend_image(original,HEIGHT,fill)
        if filename=='heightmap.bmp':
            extended.paste(Image.fromarray(height_band),(0,OLD_HEIGHT))
        elif filename in ('terrain.bmp','rivers.bmp'):
            values=np.where(mask,19 if filename=='terrain.bmp' else 255,fill).astype('uint8')
            patch=Image.fromarray(values).convert('P')
            patch.putpalette(original.getpalette())
            extended.paste(patch,(0,OLD_HEIGHT))
        save_bmp(extended, src/filename, dest/filename)
    original=Image.open(src/'trees.bmp')
    save_bmp(extend_image(original,round(original.height*HEIGHT/VANILLA_HEIGHT),0), src/'trees.bmp', dest/'trees.bmp')
    original=Image.open(src/'world_normal.bmp')
    # Match the engine's encoded up-vector used by its existing flat ocean.
    extend_image(original,HEIGHT//2,(179,179,222)).save(dest/'world_normal.bmp')
    for filename in ('colormap_rgb_cityemissivemask_a.dds','colormap_water_0.dds',
                     'colormap_water_1.dds','colormap_water_2.dds','fow_rgb_waterspec_a.dds'):
        original=Image.open(src/'terrain'/filename).convert('RGBA')
        scale=original.width/WIDTH
        hh=round(HEIGHT*scale)
        extended=extend_image(original,hh,original.getpixel((0,original.height-1)))
        if filename=='colormap_rgb_cityemissivemask_a.dds' and hh > original.height:
            ice_mask=Image.fromarray(mask.astype('uint8')*255).resize((original.width,hh-original.height),Image.Resampling.LANCZOS)
            extended.paste((205,217,221,0),(0,original.height,original.width,hh),ice_mask)
        (dest/'terrain').mkdir(exist_ok=True)
        if filename in ('colormap_water_0.dds','colormap_water_1.dds','colormap_water_2.dds','fow_rgb_waterspec_a.dds'):
            # Preserve DXT5 blocks; the Antarctic lower band uses the vanilla
            # final ocean block row, which is visually seamless at this scale.
            extend_vanilla_dxt5(src/'terrain'/filename, dest/'terrain'/filename, hh)
        else:
            extended.save(dest/'terrain'/filename)

    for filename,columns in (('buildings.txt',(4,)),('unitstacks.txt',(4,)),('weatherpositions.txt',(3,))):
        write(dest/filename,shift_delimited((src/filename).read_text(encoding='utf-8-sig'),columns,shift))
    write(dest/'adjacencies.csv',shift_delimited((src/'adjacencies.csv').read_text(encoding='utf-8-sig'),(5,7),shift,sentinel=True))
    ambient=(src/'ambient_object.txt').read_text(encoding='utf-8-sig')
    ambient=remove_southern_frame(ambient)
    ambient=re.sub(r'(position\s*=\s*\{\s*[-.\d]+\s+[-.\d]+\s+)([-.\d]+)',
                   lambda m:m[1]+f'{float(m[2])+shift:.5f}',ambient)
    write(dest/'ambient_object.txt',ambient)

    buildings=[]; stacks=[]; weather=[]; states=[]
    zh={'antarctica':'南极洲'}; en={'antarctica':'Antarctica'}
    for sector,(key,chinese,english) in enumerate(NAMES):
        sid=first_state+sector
        land=[p for p in records if p['sector']==sector and p['land']]
        sea=[p for p in records if p['sector']==sector and not p['land']]
        ports=[p for p in land if p['coastal']]
        assert land and sea and ports
        main=max(ports,key=lambda p:p['pixels'])
        state_key=f'afc_state_{key}'
        zh[state_key]=chinese;en[state_key]=english
        state_text=f'''# Generated by tools/build_antarctica_map.py. ANT holds uncolonized land without cores.
state = {{
 id = {sid}
 name = "{state_key}"
 manpower = 0
 state_category = afc_antarctic_colony
 history = {{
  owner = ANT
  controller = ANT
  set_state_flag = afc_antarctica_state
  force_disable_resistance = {{ clear = no }}
  buildings = {{ infrastructure = 1 }}
 }}
 provinces = {{ {' '.join(str(p['id']) for p in land)} }}
 local_supplies = 0.0
}}
'''
        write(output/f'history/states/{sid}-afc_{key}.txt',state_text)
        states.append({'id':sid,'key':state_key,'name_zh':chinese,'provinces':[p['id'] for p in land],
                       'ports':[p['id'] for p in ports]})
        for is_sea,items,offset in ((False,land,0),(True,sea,8)):
            rid=first_region+sector+offset
            loc=f'afc_region_{key}'+('_sea' if is_sea else '')
            zh[loc]=chinese+('外海' if is_sea else '')
            en[loc]=english+(' Sea' if is_sea else '')
            write(dest/f'strategicregions/{rid}-afc_{key}{"_sea" if is_sea else ""}.txt',region_text(rid,loc,[p['id'] for p in items],is_sea))
            x,y=max(items,key=lambda p:p['pixels'])['center']
            weather.append(f'{rid};{x:.2f};10.00;{HEIGHT-y:.2f};small')
            for p in items:
                p['region']=rid
                if not is_sea:p['state']=sid
        for p in land+sea:
            x,y=p['center']; altitude=float(height_band[y-OLD_HEIGHT,x])/10
            for typ in ((0,1,2,3,4,9,10,21,22,23,24,25,38) if p['land'] else (0,)):
                stacks.append(f'{p["id"]};{typ};{x:.2f};{altitude:.2f};{HEIGHT-y:.2f};0.00;0.30')
            if p.get('port'):
                px,py=p['port']['land'];sx,sy=p['port']['sea']
                for typ in (19,20):
                    stacks.append(f'{p["id"]};{typ};{px:.2f};9.60;{HEIGHT-py:.2f};0.00;0.30')
                # Spawn position belongs to the coastal land province; the last
                # field points to its adjacent sea province, matching vanilla.
                buildings.append(f'{sid};naval_base_spawn;{px+0.5:.2f};9.50;{HEIGHT-py-0.5:.2f};0.00;{p["port"]["sea_province"]}')
        x,y=main['center'];altitude=float(height_band[y-OLD_HEIGHT,x])/10
        for typ,count in (('arms_factory',6),('industrial_complex',6),('dockyard',6),('air_base',1),('radar_station',1),('bunker',1),('coastal_bunker',1),('supply_node',1),('rocket_site_spawn',1)):
            for i in range(count):
                buildings.append(f'{sid};{typ};{x:.2f};{altitude:.2f};{HEIGHT-y:.2f};{i*0.7:.2f};0')
    for filename,lines in (('buildings.txt',buildings),('unitstacks.txt',stacks),('weatherpositions.txt',weather)):
        # Native buildings reader treats a trailing newline as an empty record.
        with (dest/filename).open('a',encoding='utf8') as f:
            f.write('\n'.join(lines) + ('' if filename=='buildings.txt' else '\n'))
    for lang,entries in (('simp_chinese',zh),('english',en)):
        write(output/f'localisation/{lang}/afc_antarctica_map_l_{lang}.yml',f'l_{lang}:\n'+''.join(f' {k}:0 "{v}"\n' for k,v in entries.items()),bom=True)
    manifest={'source':str(game),'original_size':[WIDTH,OLD_HEIGHT],'size':[WIDTH,HEIGHT],
              'coordinate_shift':shift,'first_province':first,'first_state':first_state,'first_region':first_region,
              'coastline_source':'Natural Earth ne_110m_admin_0_countries, public domain',
              'baseline_sha256':{name:hashlib.sha256((src/name).read_bytes()).hexdigest() for name in ('provinces.bmp','definition.csv','heightmap.bmp')},
              'states':states,'provinces':records}
    write(output/'docs/antarctica/map-manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    render_preview(output,manifest,mask)
    print(f'Built {len(records)} provinces, 8 states, 16 regions, {WIDTH}x{HEIGHT}.')
    return manifest


def render_preview(output,manifest,mask):
    height=np.array(Image.open(output/'map/heightmap.bmp')).astype(float)
    sea=(26,48,62);land=(114,136,139)
    rgb=np.empty((*height.shape,3),dtype='uint8')
    for c in range(3):rgb[:,:,c]=np.where(height>95,np.clip(land[c]+(height-110)*0.36,0,255),sea[c])
    rgb[OLD_HEIGHT:][mask]=(220,233,234)
    im=Image.fromarray(rgb).resize((1400,700),Image.Resampling.LANCZOS)
    d=ImageDraw.Draw(im)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',14)
    for i,state in enumerate(manifest['states']):
        p=max((p for p in manifest['provinces'] if p.get('state')==state['id'] and p['coastal']),key=lambda p:p['pixels'])
        x,y=p['port']['land'];x=x*1400/WIDTH;y=y*700/HEIGHT
        d.ellipse((x-3,y-3,x+3,y+3),fill=(229,185,94))
        d.text((i*175+12,675),f'{i+1}. '+state['name_zh'].split('与')[0],font=font,fill=(101,137,147))
    im.save(output/'docs/antarctica/implemented-map.png')


if __name__=='__main__':
    from map_cache import build_cached
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=ROOT)
    parser.add_argument('--force',action='store_true')
    args=parser.parse_args()
    build_cached(args.game_dir, ROOT, args.output, build, args.force)
