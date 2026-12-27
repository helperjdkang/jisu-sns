"""Read-only: test which public accounts the official Business Discovery API can read. Never prints tokens or ids."""
import json, os, urllib.error, urllib.parse, urllib.request
from publish import GRAPH
IG_ID = '17841472090064283'  # same id as meta_check.py
TOK = os.environ['FACEBOOK_PAGE_TOKEN']
NAMES = ['bluebottle', 'lalalalisa_m', 'jennierubyjane', 'roses_are_rosie', 'sooyaaa__', 'thv', 'j.m',
         'uarmyhope', 'jin', 'agustd', 'eunwo.o_c', 'rkive', 'mnijungkook']
for n in NAMES:
    f = f'business_discovery.username({n}){{username,followers_count,media_count,media.limit(3){{timestamp,media_type,permalink,caption,media_url}}}}'
    try:
        with urllib.request.urlopen(f'{GRAPH}/{IG_ID}?' + urllib.parse.urlencode({'fields': f, 'access_token': TOK}), timeout=30) as r:
            b = json.load(r)['business_discovery']
        m = b.get('media', {}).get('data', [])
        print('OK  ', n, b.get('followers_count'), b.get('media_count'),
              [(x.get('timestamp'), x.get('media_type'), x.get('permalink'), 'caption' in x, 'media_url' in x) for x in m])
    except urllib.error.HTTPError as e:
        er = json.loads(e.read() or b'{}').get('error', {})
        print('FAIL', n, e.code, er.get('code'), er.get('error_subcode'), er.get('message'), er.get('error_user_title'))
