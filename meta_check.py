"""Check which Meta tokens are set and working. Prints account names only, never tokens."""
import json, os, urllib.request, urllib.parse

def get(url, params):
    q = urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(f'{url}?{q}', timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {'error': json.loads(e.read() or b'{}').get('error', {}).get('message', str(e))}

checks = {
    'THREADS_TOKEN': ('https://graph.threads.net/v1.0/me', {'fields': 'id,username'}),
    'FACEBOOK_PAGE_TOKEN': ('https://graph.facebook.com/v21.0/me', {'fields': 'id,name'}),
}
for name, (url, params) in checks.items():
    tok = os.environ.get(name, '')
    if not tok:
        print(f'{name}: not set'); continue
    print(f'{name}:', get(url, {**params, 'access_token': tok}))
    if name == 'FACEBOOK_PAGE_TOKEN':
        print('INSTAGRAM via page token:', get('https://graph.facebook.com/v21.0/17841472090064283', {'fields': 'id,username', 'access_token': tok}))
