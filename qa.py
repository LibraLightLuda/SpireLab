import core as C,overlay,time,os,sys,gzip,json
from pathlib import Path
c='DEFECT';h=C.home(c)
C.init(c,'cuda')
f=h/C.read(h/'latest.json')['file']
base=C.public(c);public,_=C.load(base);trained,_=C.load(f)
x=sum((t!=trained.state_dict()[k]).sum().item() for k,t in public.state_dict().items())
assert x>0
print('changed',x)
print('trace',sum(sum(len(json.loads(line)[-1]) for line in gzip.decompress(p.read_bytes()).splitlines()) for p in h.glob('trace-*.gz')))
C.deploy(c,f)
try:
 assert C.active(c)==f
 m,_=C.load(C.active(c))
 for p in h.glob('example-*.bin'):
  frame=p.read_bytes();r=overlay.analyze(m,frame)
  assert abs(sum(y[1] for y in r[2])-1)<.001
  assert all(C.torch.equal(t,trained.state_dict()[k]) for k,t in m.state_dict().items())
  ref=overlay.analyze(trained,frame)[2]
  print('max_abs',max(abs(x[1]-y[1]) for x,y in zip(r[2],ref)))
  assert r[2][0][0]==ref[0][0] and all(abs(x[1]-y[1])<.0001 for x,y in zip(r[2],ref))
  print(p.name,r[0],r[2][:3])
 start=time.perf_counter()
 for _ in range(50):overlay.analyze(m,(h/'example-1.bin').read_bytes())
 print('warm_ms',(time.perf_counter()-start)*20)
finally:C.deploy(c,base)
assert C.active(c)==base
print('rollback OK')



