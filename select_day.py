"""Pick today's (KST) queued content and make it the current content.

Writes content/current.json and prints key=value lines for $GITHUB_OUTPUT:
  found=true|false, date=YYYY-MM-DD, already_published=true|false
"""
import datetime, json, os, sys
from pathlib import Path
from brand import BRAND

kst = datetime.timezone(datetime.timedelta(hours=9))
date = os.environ.get('QUEUE_DATE') or datetime.datetime.now(kst).date().isoformat()
src = Path(BRAND['queue_dir']) / f'{date}.json'
out = {'date': date, 'found': 'false', 'already_published': 'false', 'video_name': BRAND['video_name'].format(date=date)}
d = None
if src.exists():
    d = json.loads(src.read_text())
    if BRAND.get('require_review_no') and not d.get('review_no'):
        print(f'{date}: no review_no (보험 광고 심의필 번호) yet, not using this day', file=sys.stderr)
        d = None
    if not BRAND.get('phone') and BRAND.get('style') != 'fortune':
        print(f"brands/{BRAND['key']}.json has no phone number, not posting", file=sys.stderr)
        d = None
if src.exists() and d:
    panels = Path(BRAND['assets_dir']) / date
    if BRAND.get('style') != 'fortune' and not (panels / 'p5.jpg').exists():
        sys.exit(f'panels missing for {date}; run "Fetch Gemini panels" first')
    d['panels_dir'] = str(panels)
    d['brand'] = BRAND['key']
    Path('content/current.json').write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    out['found'] = 'true'
    rep = Path(BRAND['published_dir']) / f'{date}.json'
    out['already_published'] = str(rep.exists()).lower()
lines = '\n'.join(f'{k}={v}' for k, v in out.items())
print(lines)
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
        f.write(lines + '\n')
