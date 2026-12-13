"""Publish today's video directly to Facebook (Reels), Instagram (Reels) and Threads.

No Metricool. Uses official Meta APIs with tokens from GitHub Secrets:
  FACEBOOK_PAGE_TOKEN  - page token (or a long-lived user token; the page token is derived)
  THREADS_TOKEN        - Threads long-lived user token

Order: Facebook first (direct file upload), Instagram (resumable file upload),
then Threads using the public Facebook video URL. Each post gets a first comment /
reply with the detail page link and the KakaoTalk consult link.

  python publish.py --dry-run   # check tokens and accounts, post nothing
  python publish.py             # publish output/jisu-sample.mp4
"""
import argparse, json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path

GRAPH = 'https://graph.facebook.com/v21.0'
THREADS = 'https://graph.threads.net/v1.0'
PAGE_ID = '434527969745416'
IG_ID = '17841472090064283'
KAKAO = 'https://open.kakao.com/me/helperjd'
PHONE = '0507-1333-4475'
ADDRESS = '대전광역시 유성구 계룡로105번길 15, 403호'
CONTENT = json.loads(Path('content/current.json').read_text())
VIDEO = Path(os.environ.get('VIDEO_PATH', 'output/jisu-sample.mp4'))
REPORT = {'batch_id': CONTENT.get('batch_id'), 'results': {}}


class ApiError(Exception):
    pass


def call(method, url, params=None, data=None, headers=None, timeout=120):
    params = params or {}
    if method == 'GET':
        url = f'{url}?{urllib.parse.urlencode(params)}'
        body = None
    else:
        body = data if data is not None else urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b'{}')
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            msg = json.loads(raw).get('error', {})
            msg = msg.get('error_user_msg') or msg.get('message') or raw[:300]
        except Exception:
            msg = raw[:300]
        raise ApiError(f'{e.code} {msg}') from None


def page_token():
    tok = os.environ['FACEBOOK_PAGE_TOKEN']
    me = call('GET', f'{GRAPH}/me', {'fields': 'id', 'access_token': tok})
    if me.get('id') == PAGE_ID:
        return tok
    # a user token was stored: derive the page token from it
    return call('GET', f'{GRAPH}/{PAGE_ID}', {'fields': 'access_token', 'access_token': tok})['access_token']


def caption():
    if CONTENT.get('caption'):
        return CONTENT['caption']
    tags = CONTENT.get('hashtags') or '#행정사 #대전행정사 #지수행정사사무소 #행정심판 #영업정지 #면허취소'
    return (f"{CONTENT['title']}\n\n"
            f"{CONTENT.get('summary', '이해를 돕기 위한 가상 사례로 핵심만 정리했어요.')}\n\n"
            f"지수행정사사무소 ☎ {PHONE}\n{ADDRESS}\n\n{tags}")


def link_comment():
    return (f"📌 자세히 보기: {CONTENT['detail_url']}\n"
            f"💬 카카오톡 상담: {KAKAO}\n☎ {PHONE}")


def wait_until(check, what, tries=40, delay=15):
    for _ in range(tries):
        state = check()
        if state == 'done':
            return
        if state == 'error':
            raise ApiError(f'{what} processing failed')
        time.sleep(delay)
    raise ApiError(f'{what} processing timed out')


def post_facebook(tok):
    size = VIDEO.stat().st_size
    step = 'start'
    try:
        start = call('POST', f'{GRAPH}/{PAGE_ID}/video_reels', {'upload_phase': 'start', 'access_token': tok})
        vid = start['video_id']
        step = 'upload'
        call('POST', start.get('upload_url') or f'https://rupload.facebook.com/video-upload/v21.0/{vid}', data=VIDEO.read_bytes(),
             headers={'Authorization': f'OAuth {tok}', 'offset': '0', 'file_size': str(size)}, timeout=600)
        step = 'finish'
        call('POST', f'{GRAPH}/{PAGE_ID}/video_reels', {'upload_phase': 'finish', 'video_id': vid,
             'video_state': 'PUBLISHED', 'description': caption(), 'access_token': tok})
    except ApiError as e:
        raise ApiError(f'reels {step}: {e}') from None

    def ready():
        st = call('GET', f'{GRAPH}/{vid}', {'fields': 'status', 'access_token': tok}).get('status', {})
        if st.get('video_status') == 'error':
            return 'error'
        return 'done' if st.get('video_status') == 'ready' else 'wait'
    wait_until(ready, 'Facebook video')
    info = call('GET', f'{GRAPH}/{vid}', {'fields': 'permalink_url,source', 'access_token': tok})
    call('POST', f'{GRAPH}/{vid}/comments', {'message': link_comment(), 'access_token': tok})
    return {'id': vid, 'url': 'https://www.facebook.com' + info.get('permalink_url', ''), 'source': info.get('source')}


def post_instagram(tok):
    size = VIDEO.stat().st_size
    url = os.environ.get('PUBLIC_VIDEO_URL', '').strip()
    if url:
        cid = call('POST', f'{GRAPH}/{IG_ID}/media', {'media_type': 'REELS', 'video_url': url,
                   'caption': caption(), 'share_to_feed': 'true', 'access_token': tok})['id']
    else:
        c = call('POST', f'{GRAPH}/{IG_ID}/media', {'media_type': 'REELS', 'upload_type': 'resumable',
                 'caption': caption(), 'share_to_feed': 'true', 'access_token': tok})
        cid = c['id']
        call('POST', c.get('uri') or f'https://rupload.facebook.com/ig-api-upload/v21.0/{cid}', data=VIDEO.read_bytes(),
             headers={'Authorization': f'OAuth {tok}', 'offset': '0', 'file_size': str(size)}, timeout=600)

    def ready():
        s = call('GET', f'{GRAPH}/{cid}', {'fields': 'status_code', 'access_token': tok}).get('status_code')
        return {'FINISHED': 'done', 'ERROR': 'error', 'EXPIRED': 'error'}.get(s, 'wait')
    wait_until(ready, 'Instagram reel')
    mid = call('POST', f'{GRAPH}/{IG_ID}/media_publish', {'creation_id': cid, 'access_token': tok})['id']
    link = call('GET', f'{GRAPH}/{mid}', {'fields': 'permalink', 'access_token': tok}).get('permalink')
    call('POST', f'{GRAPH}/{mid}/comments', {'message': link_comment(), 'access_token': tok})
    return {'id': mid, 'url': link}


def _multipart(fields, file_field, path):
    boundary = '----jisu' + str(int(time.time() * 1000))
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields]
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{file_field}"; filename="jisu.mp4"\r\n'
                 f'Content-Type: video/mp4\r\n\r\n'.encode() + path.read_bytes() + b'\r\n')
    parts.append(f'--{boundary}--\r\n'.encode())
    return b''.join(parts), f'multipart/form-data; boundary={boundary}'


def temp_public_url(path):
    """Threads only fetches from a plain public URL (not Meta CDN links).
    Try free temporary hosts in order; files there expire on their own."""
    ua = 'Mozilla/5.0 (X11; Linux x86_64) jisu-sns'
    hosts = [
        ('litterbox', 'https://litterbox.catbox.moe/resources/internals/api.php', [('reqtype', 'fileupload'), ('time', '24h')], 'fileToUpload'),
        ('tmpfiles', 'https://tmpfiles.org/api/v1/upload', [], 'file'),
        ('litterbox', 'https://litterbox.catbox.moe/resources/internals/api.php', [('reqtype', 'fileupload'), ('time', '24h')], 'fileToUpload'),
    ]
    errors = []
    for name, url, fields, ff in hosts:
        try:
            body, ctype = _multipart(fields, ff, path)
            req = urllib.request.Request(url, data=body, headers={'Content-Type': ctype, 'User-Agent': ua})
            with urllib.request.urlopen(req, timeout=300) as r:
                out = r.read().decode().strip()
            if name == 'tmpfiles':
                out = json.loads(out)['data']['url'].replace('http://', 'https://').replace('tmpfiles.org/', 'tmpfiles.org/dl/', 1)
            if out.startswith('https://'):
                print(f'temporary video URL via {name}')
                return out
            errors.append(f'{name}: {out[:120]}')
        except Exception as e:
            errors.append(f'{name}: {e}')
        time.sleep(5)
    raise ApiError('temporary upload failed: ' + ' | '.join(errors))


def post_threads(video_url):
    tok = os.environ['THREADS_TOKEN']
    uid = call('GET', f'{THREADS}/me', {'fields': 'id', 'access_token': tok})['id']
    text = caption()[:500]
    cid = call('POST', f'{THREADS}/{uid}/threads', {'media_type': 'VIDEO', 'video_url': video_url,
               'text': text, 'access_token': tok})['id']

    def ready():
        r = call('GET', f'{THREADS}/{cid}', {'fields': 'status,error_message', 'access_token': tok})
        if r.get('status') in ('ERROR', 'EXPIRED'):
            raise ApiError(f"Threads video: {r.get('error_message')}")
        return 'done' if r.get('status') == 'FINISHED' else 'wait'
    wait_until(ready, 'Threads video', delay=10)
    pid = call('POST', f'{THREADS}/{uid}/threads_publish', {'creation_id': cid, 'access_token': tok})['id']
    rid = call('POST', f'{THREADS}/{uid}/threads', {'media_type': 'TEXT', 'text': link_comment(),
               'reply_to_id': pid, 'access_token': tok})['id']
    time.sleep(5)
    call('POST', f'{THREADS}/{uid}/threads_publish', {'creation_id': rid, 'access_token': tok})
    link = call('GET', f'{THREADS}/{pid}', {'fields': 'permalink', 'access_token': tok}).get('permalink')
    return {'id': pid, 'url': link}


def dry_run():
    tok = page_token()
    page = call('GET', f'{GRAPH}/{PAGE_ID}', {'fields': 'name', 'access_token': tok})
    ig = call('GET', f'{GRAPH}/{IG_ID}', {'fields': 'username', 'access_token': tok})
    th = call('GET', f"{THREADS}/me", {'fields': 'username', 'access_token': os.environ['THREADS_TOKEN']})
    print('Facebook page :', page.get('name'))
    print('Instagram     :', ig.get('username'))
    print('Threads       :', th.get('username'))
    print('Video         :', VIDEO, VIDEO.stat().st_size if VIDEO.exists() else 'missing')
    print('--- caption ---\n' + caption() + '\n--- first comment ---\n' + link_comment())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--only', default='facebook,instagram,threads')
    a = ap.parse_args()
    if a.dry_run:
        return dry_run()
    if not VIDEO.exists():
        sys.exit(f'{VIDEO} not found')
    only = (os.environ.get('PUBLISH_ONLY') or a.only).split(',')
    tok = page_token()
    for name, fn in (('facebook', lambda: post_facebook(tok)), ('instagram', lambda: post_instagram(tok))):
        if name not in only:
            continue
        try:
            REPORT['results'][name] = r = fn()
            r.pop('source', None)
            print(f'OK  {name}: {r.get("url")}')
        except Exception as e:
            REPORT['results'][name] = {'error': str(e)}
            print(f'FAIL {name}: {e}')
    if 'threads' in only:
        try:
            url = os.environ.get('THREADS_VIDEO_URL', '').strip()
            if not url:
                raise ApiError('no public video URL (GitHub Pages is off: repository must be public with Pages enabled)')
            for _ in range(20):  # wait until the Pages URL serves the file
                try:
                    with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=30) as r:
                        if r.status == 200:
                            break
                except Exception:
                    pass
                time.sleep(15)
            REPORT['results']['threads'] = r = post_threads(url)
            print(f'OK  threads: {r.get("url")}')
        except Exception as e:
            REPORT['results']['threads'] = {'error': str(e)}
            print(f'FAIL threads: {e}')
    Path('output').mkdir(exist_ok=True)
    Path('output/publish-report.json').write_text(json.dumps(REPORT, ensure_ascii=False, indent=2))
    if REPORT['results'] and all('error' in v for v in REPORT['results'].values()):
        sys.exit(1)


if __name__ == '__main__':
    main()
