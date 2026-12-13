import re, sys, urllib.request
UA={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36'}
page=urllib.request.urlopen(urllib.request.Request(sys.argv[1],headers=UA),timeout=60).read().decode('utf-8','ignore')
urls=set(re.findall(r'https?:(?:\\/\\/|//)[a-z0-9.-]*(?:googleusercontent|gstatic|ggpht)\.com[^"\'\\s<>)]{0,200}', page))
for u in sorted(urls)[:40]: print('URL', u[:180])
for m in re.finditer(r'gg-dl|image_generation|generated_image', page): print('CTX', page[max(0,m.start()-150):m.start()+150].replace('\n',' ')[:300]); break
