"""Post the day's short Threads text (queue field "threads_post") with the page link as its first reply."""
import datetime, json, os, sys, time
from pathlib import Path
from brand import BRAND

kst = datetime.timezone(datetime.timedelta(hours=9))
date = os.environ.get('QUEUE_DATE') or datetime.datetime.now(kst).date().isoformat()
src = Path(BRAND['queue_dir']) / f'{date}.json'
report = Path(BRAND['published_dir'] + '-text') / f'{date}.json'


def main():
    post = json.loads(src.read_text()).get('threads_post') if src.exists() else None
    if not post:
        return print(f'{date}: no text post queued')
    if report.exists():
        return print(f'{date}: already posted')
    if len(post['text']) > 500:
        sys.exit('text is over the 500 character limit of Threads')
    if '--dry-run' in sys.argv:
        return print(post['text'] + '\n--- reply ---\n' + post['reply'])
    os.environ.setdefault('BRAND', BRAND['key'])
    Path('content/current.json').write_text(src.read_text())   # publish.py reads it on import
    from publish import THREADS, ApiError, call
    tok = os.environ[BRAND['threads_token_env']]
    uid = call('GET', f'{THREADS}/me', {'fields': 'id', 'access_token': tok})['id']

    def send(text, **extra):
        cid = call('POST', f'{THREADS}/{uid}/threads', {'media_type': 'TEXT', 'text': text, 'access_token': tok, **extra})['id']
        time.sleep(5)
        return call('POST', f'{THREADS}/{uid}/threads_publish', {'creation_id': cid, 'access_token': tok})['id']
    pid = send(post['text'])
    out = {'id': pid}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(out) + '\n')   # the post is live: never post it twice
    try:
        send(post['reply'], reply_to_id=pid)
        out['url'] = call('GET', f'{THREADS}/{pid}', {'fields': 'permalink', 'access_token': tok}).get('permalink')
    except ApiError as e:
        out['reply_error'] = str(e)
    report.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n')
    print('OK', out)


if __name__ == '__main__':
    main()
