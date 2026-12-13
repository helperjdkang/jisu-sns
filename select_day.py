"""Pick today's (KST) queued content and make it the current content.

Writes content/current.json and prints key=value lines for $GITHUB_OUTPUT:
  found=true|false, date=YYYY-MM-DD, already_published=true|false
"""
import datetime, json, os, sys
from pathlib import Path

kst = datetime.timezone(datetime.timedelta(hours=9))
date = os.environ.get('QUEUE_DATE') or datetime.datetime.now(kst).date().isoformat()
src = Path(f'content/queue/{date}.json')
out = {'date': date, 'found': 'false', 'already_published': 'false'}
if src.exists():
    d = json.loads(src.read_text())
    panels = Path(f'assets/queue/{date}')
    if not (panels / 'p5.jpg').exists():
        sys.exit(f'panels missing for {date}; run "Fetch Gemini panels" first')
    d['panels_dir'] = str(panels)
    Path('content/current.json').write_text(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    out['found'] = 'true'
    rep = Path(f'content/published/{date}.json')
    out['already_published'] = str(rep.exists()).lower()
lines = '\n'.join(f'{k}={v}' for k, v in out.items())
print(lines)
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
        f.write(lines + '\n')
