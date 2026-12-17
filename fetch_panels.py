"""Download each queued day's Gemini images and split every image into its top/bottom panel.

content/queue/DATE.json -> assets/queue/DATE/p0.jpg .. p5.jpg  (+ preview.jpg contact sheet)
(bohumjd: content/bohumjd/queue -> assets/bohumjd/queue)
Images are 2 stacked panels separated by a light gutter; the gutter is found by scanning rows.
"""
import io, json, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageOps
import numpy as np

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 Safari/537.36'}

def download(url):
    for suffix in ('=s0', '=s2048', ''):
        try:
            with urllib.request.urlopen(urllib.request.Request(url + suffix, headers=UA), timeout=60) as r:
                return Image.open(io.BytesIO(r.read())).convert('RGB')
        except Exception as e:
            err = e
    raise SystemExit(f'download failed: {url[:60]}... {err}')

def trim_border(im):
    """Cut the light outer margin and the dark panel frame (only near the edges)."""
    a = np.asarray(im.convert('L')).astype(int)
    h, w = a.shape
    dark = a < 110
    r = dark.mean(axis=1) > 0.5
    c = dark.mean(axis=0) > 0.5
    top = next((i for i in range(int(h * .15)) if r[i]), 0)
    bot = next((i for i in range(h - 1, int(h * .85), -1) if r[i]), h - 1)
    lef = next((i for i in range(int(w * .15)) if c[i]), 0)
    rig = next((i for i in range(w - 1, int(w * .85), -1) if c[i]), w - 1)
    im = im.crop((lef, top, rig + 1, bot + 1))
    w, h = im.size
    m = max(4, w // 120)
    return im.crop((m, m, w - m, h - m))

def split(im):
    """Find the gutter: the longest run of near-white rows in the middle 30-70% band."""
    a = np.asarray(im.convert('L')).astype(float)
    h = a.shape[0]
    lo, hi = int(h * 0.30), int(h * 0.70)
    bright = (a[lo:hi] > 225).mean(axis=1) > 0.9
    best, cur, start = (0, h // 2, h // 2), 0, 0
    for i, v in enumerate(bright):
        if v:
            if cur == 0:
                start = i
            cur += 1
            if cur > best[0]:
                best = (cur, lo + start, lo + i)
        else:
            cur = 0
    g0, g1 = (best[1], best[2]) if best[0] >= 3 else (h // 2, h // 2)
    return [trim_border(im.crop((0, 0, im.width, g0))), trim_border(im.crop((0, g1 + 1, im.width, h)))]

def main(dates):
    queues = [(Path('content/queue'), Path('assets/queue')), (Path('content/bohumjd/queue'), Path('assets/bohumjd/queue'))]
    for f, assets in sorted((f, a) for q, a in queues for f in q.glob('*.json')):
        d = json.loads(f.read_text())
        if dates and d['date'] not in dates:
            continue
        if not d.get('images'):
            print('no images yet', f); continue
        out = assets / d['date']
        if (out / 'p5.jpg').exists() and not dates:
            print('skip', d['date']); continue
        out.mkdir(parents=True, exist_ok=True)
        panels = []
        for url in d['images']:
            img = download(url)
            print(d['date'], 'image', img.size)
            panels += split(img)
        for i, p in enumerate(panels[:6]):
            p.save(out / f'p{i}.jpg', quality=92)
        thumbs = [ImageOps.contain(p, (360, 360)) for p in panels[:6]]
        sheet = Image.new('RGB', (370 * 2, 370 * 3), 'white')
        for i, t in enumerate(thumbs):
            sheet.paste(t, ((i % 2) * 370, (i // 2) * 370))
        sheet.save(out / 'preview.jpg', quality=80)
        print('saved', out, [p.size for p in panels])

if __name__ == '__main__':
    main(sys.argv[1:])
