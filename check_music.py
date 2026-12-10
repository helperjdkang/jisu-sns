"""Check every track in music.json downloads (run in GitHub Actions)."""
import json, urllib.request
bad = 0
for t in json.load(open('music.json'))['tracks']:
    try:
        with urllib.request.urlopen(urllib.request.Request(t['url'], headers={'User-Agent': 'Mozilla/5.0', 'Range': 'bytes=0-1023'}), timeout=30) as r:
            print('OK ', r.status, t['title'])
    except Exception as e:
        bad += 1
        print('BAD', t['title'], e)
print(f'{bad} broken')
