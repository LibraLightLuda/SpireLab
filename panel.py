import core as C, argparse, time, math
def run(m,n,workers,asc,seed,sha):
 c=C.CHAR
 out=C.home(c)/f'panel-{asc}-{sha[:10]}-{seed}.json'
 result=dict(game=C.GAME,character=c,asc=asc,sha=sha,seed=seed,workers=workers,episodes=[],seconds=0)
 with C.Pool(workers,asc) as pool:
  st=time.monotonic()
  for j in range(0,n,workers):
   seeds={i:f'CAL{seed}X{j+i}' for i in range(min(workers,n-j))}
   frames=pool.request(seeds)
   records={i:{} for i in seeds}
   while frames:
    if C.Path('STOP-PANEL').exists():return
    obs={i:C.parse(f) for i,f in frames.items()}
    for i,o in list(obs.items()):
     if o.stuck or o.steps>10000:raise ValueError('bad state')
     if o.done:
      result['episodes'].append(dict(seed=seeds[i],win=int(o.victory),floor=o.floor,actions=o.steps,values=records[i]))
      del obs[i]
    if not obs:break
    ids,_,values=C.infer(m,list(obs.values()))
    for (i,o),v in zip(obs.items(),values):
     # At most one observation per independent run per stratum.
     records[i].setdefault(stratum(o),[v,o.hp/max(o.max_hp,1),o.floor])
    frames=pool.request(dict(zip(obs,ids)))
   result['seconds']=time.monotonic()-st
   count=len(result['episodes']);w=sum(e['win'] for e in result['episodes'])
   result.update(wins=w,ci=C.wilson(w,count),rate=w/count,sps=sum(e['actions'] for e in result['episodes'])/result['seconds'])
   C.write(out,result);print(c,asc,count,w,round(result['sps'],1),flush=True)
 return result
def stratum(o):return f'{o.act}-{int(o.in_combat)}'
def estimate(o,value,sha):
 import numpy as np
 panels=sorted(C.home(C.CHAR).glob(f'panel-{int(o.tok_feats[0,2])}-{sha[:10]}-*.json'),key=lambda x:x.stat().st_mtime,reverse=True)
 runs={}
 for path in panels:
  p=C.read(path)
  if p['sha']==sha and p['game']==C.GAME:
   for e in p['episodes']:runs[e['seed']]=e
 entries=[(e['values'][stratum(o)],e['win']) for e in runs.values() if stratum(o) in e['values']]
 if len(entries)<24:return '동일 모델·승천·막 표본 부족'
 # Fixed-width cohorts by model value, fall back to same act/combat if too sparse.
 group=[w for (v,h,f),w in entries if math.floor(v/1.5)==math.floor(value/1.5)]
 if len(group)<20:group=[w for _,w in entries];label='같은 막·전투 여부'
 else:label='같은 막·가치 구간'
 w,n=sum(group),len(group);lo,hi=C.wilson(w,n)
 return f'{label} 클리어 {w/n:.0%} · {w}/{n} (95% {lo:.0%}~{hi:.0%})'
if __name__=='__main__':
 p=argparse.ArgumentParser()
 p.add_argument('char');p.add_argument('asc',type=int);p.add_argument('n',type=int)
 p.add_argument('--workers',type=int,default=8);p.add_argument('--seed',type=int,default=193)
 a=p.parse_args();C.init(a.char,'auto',2,.47)
 path=C.active(a.char);m,_=C.load(path)
 run(m,a.n,a.workers,a.asc,a.seed,C.digest(path))

