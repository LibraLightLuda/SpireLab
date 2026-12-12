import core as C,sys,urllib.request,shutil
for c in sys.argv[1:] or C.FILES:
 f=C.public(c);f.parent.mkdir(exist_ok=True)
 entry=C.read('weights.json')[c]
 if f.exists() and C.digest(f)==entry['sha']:print(c,'OK');continue
 tmp=f.with_suffix('.downloading')
 with urllib.request.urlopen(entry['url'],timeout=60) as src,open(tmp,'wb') as dest:shutil.copyfileobj(src,dest)
 if C.digest(tmp)!=entry['sha']:raise RuntimeError('SHA-256 mismatch')
 C.replace(tmp,f);print(c,'OK')
