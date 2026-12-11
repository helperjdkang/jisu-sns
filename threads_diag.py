"""Create (but never publish) Threads video containers from different URLs to see which host Threads accepts."""
import os, time, json, urllib.parse, urllib.request
from publish import call, GRAPH, THREADS, IG_ID, page_token
tok = os.environ['THREADS_TOKEN']
uid = call('GET', f'{THREADS}/me', {'fields': 'id', 'access_token': tok})['id']
ptok = page_token()
ig = call('GET', f'{GRAPH}/{IG_ID}/media', {'fields': 'id,media_url', 'limit': 1, 'access_token': ptok})['data'][0]
reels = call('GET', f'{GRAPH}/434527969745416/video_reels', {'fields': 'id', 'limit': 1, 'access_token': ptok})['data']
fb = call('GET', f'{GRAPH}/{reels[0]["id"]}', {'fields': 'source', 'access_token': ptok}).get('source') if reels else None
urls = {'instagram_media_url': ig.get('media_url'), 'facebook_source': fb,
        'public_sample': 'https://download.samplelib.com/mp4/sample-5s.mp4'}
for name, u in urls.items():
    if not u:
        print(name, 'no url'); continue
    try:
        cid = call('POST', f'{THREADS}/{uid}/threads', {'media_type': 'VIDEO', 'video_url': u, 'text': 'diag', 'access_token': tok})['id']
        for _ in range(18):
            r = call('GET', f'{THREADS}/{cid}', {'fields': 'status,error_message', 'access_token': tok})
            if r.get('status') != 'IN_PROGRESS':
                break
            time.sleep(10)
        print(name, r)
    except Exception as e:
        print(name, 'ERR', e)
