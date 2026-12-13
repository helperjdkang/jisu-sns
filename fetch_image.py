"""Download the full image behind a Gemini public share link (share.gemini.google/...)."""
import re, sys, urllib.request, html
from pathlib import Path

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.geturl(), r.headers.get('Content-Type', ''), r.read()

def image_from_share(url):
    final, ctype, body = get(url)
    if ctype.startswith('image/'):
        return body
    page = body.decode('utf-8', 'ignore')
    cands = re.findall(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page)
    cands += re.findall(r'https://lh3\.googleusercontent\.com/[A-Za-z0-9_\-/=.%]+', page)
    print('page:', final, len(page), 'candidates:', len(cands))
    best = None
    for c in cands:
        c = html.unescape(c)
        for variant in (re.sub(r'=[swh]\d+.*$', '', c) + '=s0', c):
            try:
                _, t, data = get(variant)
            except Exception as e:
                continue
            if t.startswith('image/') and (best is None or len(data) > len(best)):
                best = data
    if not best:
        raise SystemExit('no image found on share page')
    return best

if __name__ == '__main__':
    data = image_from_share(sys.argv[1])
    out = Path(sys.argv[2] if len(sys.argv) > 2 else 'output/share.png')
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(data)
    from PIL import Image
    print('saved', out, len(data), Image.open(out).size)
