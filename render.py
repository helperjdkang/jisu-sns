"""Generate a captioned Korean webtoon video with MeloTTS narration (no API key)."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import urllib.error
import urllib.request
import wave
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont, ImageOps
import base64
import io
from brand import BRAND

OUT = Path('output')
CONTENT = json.loads(Path('content/current.json').read_text())
CARDS = [(s['heading'], s['title'], s['narration']) for s in CONTENT['scenes']]

def run(args):
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL)

def duration(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', str(path)], text=True))

def font(size):
    candidates = [Path(os.environ.get('KOREAN_FONT', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'))]
    candidates += list(Path('/usr/share/fonts').rglob('*CJK*Regular*'))
    for path in candidates:
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    raise SystemExit('Korean font not found. Install fonts-noto-cjk.')

def scene_image(i):
    """One panel per scene: assets/panels/p{i}.jpg, or a cell of the legacy atlas."""
    panel = Path(CONTENT.get('panels_dir', 'assets/panels')) / f'p{i}.jpg'
    if panel.is_file():
        im = Image.open(panel).convert('RGB')
        if i % 2 == 1:  # bottom panels carry Gemini's corner mark; trim the last 8%
            im = im.crop((0, 0, im.width, int(im.height * 0.92)))
        return im
    atlas = Image.open(io.BytesIO(base64.b64decode(Path(CONTENT['atlas']).read_text()))).convert('RGB')
    cols, rows = CONTENT['columns'], CONTENT['rows']
    w, h = atlas.size
    x, y = i % cols, i // cols
    return atlas.crop((x*w//cols, y*h//rows, (x+1)*w//cols, (y+1)*h//rows))

def card(i, heading, title, narration):
    if BRAND.get('style') == 'fortune':
        import fortune_cards
        fortune_cards.draw(CONTENT['scenes'][i]).save(OUT/f'card-{i}.png')
        return
    from PIL import ImageFilter, ImageEnhance
    src = scene_image(i)
    # blurred fill behind, sharp full-width panel on top so nothing is cropped sideways
    im = ImageEnhance.Brightness(ImageOps.fit(src, (1080,1920)).filter(ImageFilter.GaussianBlur(30))).enhance(.55)
    ph = round(1080 * src.height / src.width)
    im.paste(src.resize((1080, ph), Image.Resampling.LANCZOS), (0, 230))
    overlay = Image.new('RGBA', im.size, (0,0,0,0))
    d = ImageDraw.Draw(overlay)
    d.rectangle((0,0,1080,230), fill=(12,25,40,210))
    d.text((65,68), heading, font=font(48), fill='white')
    d.text((65,145), CONTENT.get('header_note') or BRAND['header_note'], font=font(28), fill='#ead8b6')
    d.rounded_rectangle((50,1150,1030,1345), radius=30, fill=(255,255,255,238))
    d.multiline_text((540,1247), title, font=font(54), fill='#10263d', spacing=16, anchor='mm', align='center')
    d.rectangle((0,1370,1080,1920), fill=(12,25,40,225))
    words = narration.split()
    lines, line = [], ''
    for word in words:
        trial = (line+' '+word).strip()
        if d.textbbox((0,0),trial,font=font(40))[2] > 850:
            lines.append(line)
            line = word
        else:
            line = trial
    if line:
        lines.append(line)
    d.multiline_text((75,1410), '\n'.join(lines), font=font(40), fill='white', spacing=17)
    d.text((75,1660), BRAND['name'], font=font(38), fill='#e1be83')
    d.text((75,1720), ('☎ 전화 상담 ' if BRAND['key'] != 'jisu' else '') + BRAND['phone'], font=font(45), fill='white')
    d.rounded_rectangle((830,1675,965,1755), radius=18, fill='#e1be83')
    if BRAND['key'] == 'jisu':
        d.text((851,1685), BRAND['badge'], font=font(42), fill='#10263d')
    else:
        d.text((897,1715), BRAND['badge'], font=font(42), fill='#10263d', anchor='mm')
    if i == len(CARDS)-1 and BRAND.get('address'):
        d.text((75,1790), BRAND['address'], font=font(28), fill='white')
    # insurance ads: required notices on the last card, review number on every card
    if i == len(CARDS)-1 and BRAND.get('notice'):
        d.multiline_text((75,1790), '\n'.join(BRAND['notice']), font=font(24), fill='#d9dee5', spacing=8)
    if CONTENT.get('review_no'):
        d.text((1005,1890), CONTENT['review_no'], font=font(22), fill='#b8c2cc', anchor='rs')
    Image.alpha_composite(im.convert('RGBA'), overlay).convert('RGB').save(OUT/f'card-{i}.png')


_MELO = None

def speak(i, text):
    """Korean narration with MeloTTS (open source, runs locally, no API key)."""
    global _MELO
    if _MELO is None:
        from melo.api import TTS
        _MELO = TTS(language='KR', device='cpu')
    path = OUT / f'voice-{i}.wav'
    _MELO.tts_to_file(text, _MELO.hps.data.spk2id['KR'], str(path), speed=float(os.environ.get('TTS_SPEED', '1.1')), quiet=True)
    if not path.is_file() or path.stat().st_size < 1000:
        raise SystemExit('MeloTTS produced no audio.')
    return path

def pick_track():
    """Rotate through music.json, one track per video (MUSIC_INDEX overrides)."""
    import datetime
    tracks = json.loads(Path('music.json').read_text())['tracks']
    idx = os.environ.get('MUSIC_INDEX')
    idx = int(idx) if idx not in (None, '') else datetime.date.today().toordinal()
    t = tracks[idx % len(tracks)]
    path = OUT / 'bgm.m4a'
    req = urllib.request.Request(t['url'], headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=120) as r:
        path.write_bytes(r.read())
    if path.stat().st_size < 10000:
        raise SystemExit('Background music download failed.')
    return path, t['title']

def mix_music(video, bgm, out, seconds):
    """Music under the narration: quiet bed, ducked further while the voice speaks, faded in/out."""
    fade_out = max(seconds - 2.5, 0)
    graph = ('[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[v1][v2];'
             f'[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.32,afade=t=in:d=1.5,afade=t=out:st={fade_out}:d=2.5[m];'
             '[m][v1]sidechaincompress=threshold=0.02:ratio=6:attack=30:release=500[md];'
             '[v2][md]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]')
    run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(video), '-i', str(bgm),
         '-filter_complex', graph, '-map', '0:v', '-map', '[a]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-profile:v', 'high', '-level', '4.1', '-pix_fmt', 'yuv420p', '-r', '30', '-g', '60', '-c:a', 'aac', '-b:a', '128k', '-ar', '48000',
         '-t', f'{seconds:.2f}', '-movflags', '+faststart', str(out)])

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--visual-only', action='store_true', help='Local rendering check; no narration')
    args = p.parse_args()
    OUT.mkdir(exist_ok=True)
    lengths = []
    for i, (heading, title, text) in enumerate(CARDS):
        card(i, heading, title, text)
        voice = None if args.visual_only else speak(i, text)
        seconds = 5.0 if voice is None else duration(voice) + .5
        lengths.append(seconds)
        cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-loop', '1', '-i', str(OUT / f'card-{i}.png')]
        cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=24000:cl=mono'] if voice is None else ['-i', str(voice)]
        cmd += ['-vf', "zoompan=z='min(zoom+0.00004,1.01)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=25", '-af', 'apad', '-t', str(seconds), '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '24', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ar', '24000', str(OUT / f'segment-{i}.mp4')]
        run(cmd)
    (OUT / 'concat.txt').write_text(''.join(f"file 'segment-{i}.mp4'\n" for i in range(len(CARDS))))
    run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(OUT / 'concat.txt'), '-c', 'copy', str(OUT / 'joined.mp4')])
    seconds_total = duration(OUT / 'joined.mp4')
    bgm, bgm_title = pick_track()
    mix_music(OUT / 'joined.mp4', bgm, OUT / 'jisu-sample.mp4', seconds_total)
    (OUT / 'manifest.json').write_text(json.dumps({'sample_only': False, 'batch_id': CONTENT['batch_id'], 'detail_url': CONTENT.get('detail_url'), 'voice': 'MeloTTS-KR', 'has_narration': not args.visual_only, 'bgm': bgm_title, 'seconds': duration(OUT / 'jisu-sample.mp4'), 'cards': CARDS}, ensure_ascii=False, indent=2))
    print('Rendered jisu-sample.mp4; no social post was created.')

if __name__ == '__main__':
    main()
