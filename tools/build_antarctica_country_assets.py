"""Small original neutral flag and UI textures; independent of the map build."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]


def build():
    for folder, size in (('', (82, 52)), ('medium', (41, 26)), ('small', (10, 7))):
        target = ROOT / 'gfx/flags' / folder / 'ANT.tga'
        target.parent.mkdir(parents=True, exist_ok=True)
        flag = Image.new('RGBA', size, (210, 221, 225, 255))
        draw = ImageDraw.Draw(flag)
        draw.rectangle((0, size[1]*3//4, size[0], size[1]), fill=(156, 183, 191))
        flag.save(target)
    target = ROOT / 'gfx/interface/afc_antarctica_shell.tga'
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.new('RGB', (550, 1600), (34, 38, 40)).save(target)
    for language, name in (('simp_chinese', '\u5357\u6781\u533a\u57df'), ('english', 'Antarctic Region')):
        entries = {'afc_antarctica_region': name, 'ANT': name, 'ANT_DEF': name, 'ANT_ADJ': name,
                   'afc_antarctica_shell': name, 'afc_antarctica_shell_tree': name}
        for ideology in ('neutrality', 'democratic', 'fascism', 'communism'):
            for suffix in ('', '_DEF', '_ADJ'):
                entries[f'ANT_{ideology}{suffix}'] = name
        text = f'l_{language}:\n' + ''.join(f' {k}:0 "{v}"\n' for k, v in entries.items())
        (ROOT / f'localisation/{language}/afc_antarctica_shell_l_{language}.yml').write_text(text, encoding='utf-8-sig')


if __name__ == '__main__':
    build()
