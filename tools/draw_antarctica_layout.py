from PIL import Image, ImageDraw, ImageFont

base = Image.open('D:/Africa colonize/docs/world-normal-preview.png').convert('RGBA')
canvas = Image.new('RGBA', (1400, 960), (17, 42, 60, 255))
canvas.alpha_composite(base.resize((1400, 510)), (0, 0))
d = ImageDraw.Draw(canvas)
poly = [(115,690),(170,650),(245,625),(330,612),(420,600),(510,610),(590,625),(670,612),(750,600),(835,610),(920,632),(1010,625),(1100,645),(1190,675),(1285,720),(1240,780),(1160,815),(1060,832),(960,845),(860,838),(760,850),(660,842),(560,850),(460,835),(360,820),(265,800),(180,770)]
d.polygon(poly, fill=(232,236,238,255), outline=(95,105,112,255), width=3)
d.line(poly + [poly[0]], fill=(255,255,255,255), width=5)
sectors = [((115,690),(250,625),(260,800)),((250,625),(385,605),(380,825)),((385,605),(525,607),(515,845)),((525,607),(670,612),(660,845)),((670,612),(815,606),(810,845)),((815,606),(960,632),(955,838)),((960,632),(1110,642),(1100,825)),((1110,642),(1285,720),(1160,815))]
for i, (a, b, c) in enumerate(sectors, 1):
    d.line([a, b, c], fill=(130,140,148,255), width=2)
    x, y = (a[0]+b[0]+c[0])//3, (a[1]+b[1]+c[1])//3
    d.ellipse((x-14,y-14,x+14,y+14), fill=(190,60,55,255), outline='white', width=2)
    d.text((x-7,y-8), str(i), fill='white', font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16))
font = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 26)
small = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 18)
d.text((35,530), '南极州布局草图（向南扩展地图画布）', font=font, fill='white')
d.text((90,865), '港口方向：南美洲', font=small, fill=(130,220,255)); d.line((250,845,330,815), fill=(130,220,255), width=4)
d.text((1020,865), '港口方向：南非', font=small, fill=(130,220,255)); d.line((1080,845,1050,810), fill=(130,220,255), width=4)
d.text((30,925), '红点=候选港口；数字=8 个殖民地块；现有大陆位置保持不变', font=small, fill=(220,230,235))
canvas.convert('RGB').save('D:/Africa colonize/docs/antarctica-layout-draft.png')
