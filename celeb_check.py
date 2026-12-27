"""Read-only: show token permissions and test Business Discovery. Never prints tokens or ids."""
import json, os, urllib.error, urllib.parse, urllib.request
G = 'https://graph.facebook.com/v21.0'
IG_ID = '17841472090064283'  # same id as meta_check.py
def get(path, **p):
    try:
        with urllib.request.urlopen(f'{G}/{path}?' + urllib.parse.urlencode(p), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {'error': json.loads(e.read() or b'{}').get('error', {}).get('message')}
for name in ('FACEBOOK_PAGE_TOKEN', 'INSTAGRAM_TOKEN'):
    t = os.environ.get(name)
    if not t:
        print('RES', name, 'not set'); continue
    d = get('debug_token', input_token=t, access_token=t)
    x = d.get('data', {})
    print('RES', name, 'type', x.get('type'), 'valid', x.get('is_valid'), 'expires', x.get('expires_at'), 'app', x.get('application'), 'scopes', x.get('scopes'), d.get('error'))
    for n in ('bluebottle', 'jennierubyjane'):
        r = get(IG_ID, fields=f'business_discovery.username({n}){{followers_count,media_count}}', access_token=t)
        b = r.get('business_discovery', {})
        print('RES', name, n, b.get('followers_count'), b.get('media_count'), r.get('error'))
