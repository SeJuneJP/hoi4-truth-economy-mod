"""Layout concept only; does not modify the game's map files."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
W, H, S = 1400, 710, 2
ocean = (26, 48, 62)
canvas = Image.new('RGB', (W*S, H*S), ocean)
height = Image.open('D:/SteamLibrary/steamapps/common/Hearts of Iron IV/map/heightmap.bmp').convert('L')
height = height.resize((W*S, 509*S), Image.Resampling.LANCZOS)
a = np.asarray(height).astype(float)
land = a > 95
rgb = np.zeros((*a.shape, 3), dtype=np.uint8)
for c, (sea, ground) in enumerate(zip(ocean, (114, 136, 139))):
    rgb[:,:,c] = np.where(land, np.clip(ground+(a-110)*0.36, 0, 255), sea)
canvas.paste(Image.fromarray(rgb), (0,0))
data = json.loads((ROOT/'docs/antarctica-natural-earth.geojson').read_text(encoding='utf8'))
feature = next(f for f in data['features'] if f['properties'].get('ADMIN') == 'Antarctica')
mask = Image.new('L', canvas.size)
md = ImageDraw.Draw(mask)
for polygon in feature['geometry']['coordinates']:
    for i, ring in enumerate(polygon):
        pts = [((lon+180)/360*W*S, (535+(-lat-60)*9)*S) for lon,lat in ring]
        md.polygon(pts, fill=255 if i == 0 else 0)
ice = Image.new('RGB', canvas.size, (220,233,234))
idraw = ImageDraw.Draw(ice)
for y in range(535*S,H*S):
    v = int(231-15*(y/S-535)/(H-535))
    idraw.line((0,y,W*S,y), fill=(v-8,v+2,v+3))
canvas.paste(ice,(0,0),mask)
edge = mask.filter(ImageFilter.MaxFilter(7))
edge = Image.fromarray(np.maximum(np.asarray(edge).astype(int)-np.asarray(mask).astype(int),0).astype('uint8'))
canvas.paste(Image.new('RGB',canvas.size,(80,121,135)),(0,0),edge)
line_mask = Image.new('L',canvas.size)
ld = ImageDraw.Draw(line_mask)
for lon in (-135,-90,-45,0,45,90,135):
    x=(lon+180)/360*W*S
    ld.line((x,530*S,x,H*S),fill=110,width=2)
line_mask = Image.fromarray(np.minimum(np.asarray(line_mask),np.asarray(mask)))
canvas.paste(Image.new('RGB',canvas.size,(104,141,151)),(0,0),line_mask)
d=ImageDraw.Draw(canvas)
def label(x,y,text,size=18,fill=(205,223,228)):
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',size*S)
    d.text((x*S,y*S),text,font=font,fill=fill)
label(30,22,'南极洲 · 半幅露出方案',26)
label(31,62,'布局预览 / 原有大陆保持位置',14,(161,187,197))
label(200,538,'南 太 平 洋',15,(99,140,159))
label(595,537,'南 大 西 洋',15,(99,140,159))
label(1005,538,'印 度 洋',15,(99,140,159))
label(441,574,'南极半岛',13)
label(745,665,'南  极  洲',25,(89,121,133))
label(1030,682,'内陆延伸至画面之外 ↓',13,(89,121,133))
canvas.resize((W,H),Image.Resampling.LANCZOS).save(ROOT/'docs/antarctica-layout-half.png')
