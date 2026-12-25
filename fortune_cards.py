"""Night-sky cards for the unsejd fortune account, drawn from the site's own art (no image generation).

Scene "layout": cover | text | outro (big art), zodiac (rows of animals), animals (animals side by side),
tarot3 (three face-down cards), tarot (one open card).
"""
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ART = Path('assets/unsejd')
W, H = 1080, 1920
WHITE, GOLD, SOFT = '#FFFFFF', '#FFD98A', '#C9CFE6'
ANIMALS = ['쥐', '소', '호랑이', '토끼', '용', '뱀', '말', '양', '원숭이', '닭', '개', '돼지']


def font(size, bold=True):
    name = 'NotoSansCJK-Bold.ttc' if bold else 'NotoSansCJK-Regular.ttc'
    for p in [Path('/usr/share/fonts/opentype/noto') / name, *Path('/usr/share/fonts').rglob(name)]:
        if p.is_file():
            return ImageFont.truetype(str(p), size, index=1)  # index 1 = Korean
    raise SystemExit('Korean font not found. Install fonts-noto-cjk.')


def background():
    im = Image.new('RGB', (1, H))
    top, bottom = (16, 20, 44), (52, 36, 88)
    for y in range(H):
        t = y / (H - 1)
        im.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    im = im.resize((W, H))
    d, rnd = ImageDraw.Draw(im), random.Random(27)
    for _ in range(120):
        x, y, r = rnd.randrange(W), rnd.randrange(H), rnd.choice((1, 1, 2, 3))
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice(('#8E97C4', '#FFE9B8', '#5F68A0')))
    return im


def picture(im, path, box, radius=36, frame=True, centering=(.5, .5)):
    """Paste art cropped to box=(x0,y0,x1,y1) with rounded corners."""
    w, h = box[2] - box[0], box[3] - box[1]
    art = ImageOps.fit(Image.open(path).convert('RGB'), (w, h), Image.Resampling.LANCZOS, centering=centering)
    mask = Image.new('L', (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius * 2, fill=255)
    im.paste(art, box[:2], mask.resize((w, h), Image.Resampling.LANCZOS))
    if frame:
        ImageDraw.Draw(im).rounded_rectangle(box, radius, outline=GOLD, width=4)


def centered(d, text, y, f, fill, spacing=16):
    box = d.multiline_textbbox((W / 2, y), text, font=f, spacing=spacing, anchor='ma', align='center')
    if box[0] < 60 or box[2] > W - 60:
        raise SystemExit(f'text too wide for the card: {text!r}')
    d.multiline_text((W / 2, y), text, font=f, fill=fill, spacing=spacing, anchor='ma', align='center')
    return box[3]


def draw(scene):
    im = background()
    d = ImageDraw.Draw(im)
    f = font(38)
    w = d.textlength(scene['heading'], font=f)
    d.rounded_rectangle((W / 2 - w / 2 - 34, 226, W / 2 + w / 2 + 34, 300), 37, fill=GOLD)
    d.text((W / 2, 263), scene['heading'], font=f, fill='#141A33', anchor='mm')
    layout = scene['layout']
    centered(d, scene['title'], 336, font(82 if layout == 'cover' else 72), WHITE, 18)
    body_y = 1390
    if layout in ('cover', 'text', 'outro'):
        path = ART / scene['art']
        if scene['art'].startswith('animal/'):
            picture(im, path, (200, 640, 880, 1320), centering=(.5, .5))
        else:
            picture(im, path, (240, 600, 840, 1350))
    elif layout == 'zodiac':
        body_y = 1500
        for i, (name, line) in enumerate(scene['rows']):
            y = 590 + i * 222
            d.rounded_rectangle((70, y, W - 70, y + 200), 32, fill='#262C54')
            picture(im, ART / f'animal/{ANIMALS.index(name)}.webp', (90, y + 18, 254, y + 182), 26, False)
            d.text((286, y + 60), name + '띠', font=font(44), fill=GOLD, anchor='lm')
            f = font(41)
            if d.textlength(line, font=f) > W - 70 - 286 - 24:
                raise SystemExit(f'zodiac line too long: {line}')
            d.text((286, y + 134), line, font=f, fill=WHITE, anchor='lm')
    elif layout == 'animals':
        n = len(scene['animals'])
        w = min(300, (W - 120 - 24 * (n - 1)) // n)
        x = (W - (w * n + 24 * (n - 1))) // 2
        for name in scene['animals']:
            picture(im, ART / f'animal/{ANIMALS.index(name)}.webp', (x, 760, x + w, 760 + w))
            d.text((x + w / 2, 760 + w + 60), name + '띠', font=font(52), fill=GOLD, anchor='mm')
            x += w + 24
        body_y = 1290
    elif layout == 'tarot3':
        for i in range(3):
            x = 78 + i * 316
            picture(im, ART / 'tarot/back.webp', (x, 680, x + 292, 1167), 22)
            d.text((x + 146, 1240), f'{i + 1}번', font=font(58), fill=GOLD, anchor='mm')
    elif layout == 'tarot':
        picture(im, ART / scene['art'], (320, 600, 760, 1333), 24)
    if scene.get('body'):
        centered(d, scene['body'], body_y, font(45), WHITE if layout != 'zodiac' else SOFT, 14)
    d.text((W / 2, 1625), '운세JD  ·  unsejd.com', font=font(36), fill=GOLD, anchor='mm')
    d.text((W / 2, 1678), '재미와 생활 참고용으로 읽어 주세요', font=font(28, False), fill=SOFT, anchor='mm')
    return im
