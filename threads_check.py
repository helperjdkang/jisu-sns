"""Create (never publish) a Threads video container from a URL and report its processing status."""
import os, sys, time
from publish import call, THREADS
tok = os.environ['THREADS_TOKEN']
uid = call('GET', f'{THREADS}/me', {'fields': 'id', 'access_token': tok})['id']
cid = call('POST', f'{THREADS}/{uid}/threads', {'media_type': 'VIDEO', 'video_url': sys.argv[1], 'text': 'check', 'access_token': tok})['id']
for _ in range(30):
    r = call('GET', f'{THREADS}/{cid}', {'fields': 'status,error_message', 'access_token': tok})
    if r.get('status') != 'IN_PROGRESS':
        break
    time.sleep(10)
print('THREADS CHECK', r)
