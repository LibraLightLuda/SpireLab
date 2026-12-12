"""Bounded search on replayable headless states, sampling hidden futures anew."""
from collections import defaultdict
import core as C
import math
def key(o):
 return (o.header[:12].tobytes(),o.tok_ints.tobytes(),o.tok_feats.tobytes(),o.cand_ints.tobytes(),o.cand_feats.tobytes())
def search(m,pool,seed,prefix,steps,horizon,desc):
 frame=pool.request({0:seed})[0]
 for i in prefix:frame=pool.request({0:i})[0]
 initial=C.parse(frame)
 if initial.done or initial.stuck:raise ValueError('종료된 위치')
 if C.np.isin(initial.tok_ints[:,2],[16,17,18]).any():raise ValueError('공개된 드로우 순서가 있는 지점은 분기할 수 없습니다.')
 tables={};paths=[];rolled=0
 for start in range(0,steps,pool.n):
  if C.Path('STOP').exists():raise InterruptedError()
  ids=list(range(min(pool.n,steps-start)))
  frames=pool.request({i:dict(op='reset',mode='run',seed=seed,ascension=pool.asc,character=C.CHAR,labels=True,privileged=False,loop_cut=True,replay=prefix,base_combats=initial.combats_won,branch=417901+start+i) for i in ids})
  lines={i:[] for i in ids};trail=defaultdict(list);reward=defaultdict(float);rounds=defaultdict(int)
  for depth in range(horizon+1):
   obs={i:C.parse(f) for i,f in frames.items()}
   if depth==0:
    for o in obs.values():
     if o.labels!=initial.labels or o.cand_ints.tolist()!=initial.cand_ints.tolist() or o.hp!=initial.hp:raise ValueError('분기 후 공개 행동 불일치')
   live={i:o for i,o in obs.items() if not o.done}
   for i,o in obs.items():
    if o.stuck:raise RuntimeError('엔진 진행 불가')
    if o.done:reward[i]+=1 if o.victory else -1
   if not live:break
   _,probs,values=C.infer(m,list(live.values()))
   actions={}
   for (i,o),pr,v in zip(live.items(),probs,values):
    if depth==horizon or (initial.in_combat and not o.in_combat):
     reward[i]+=.2*math.tanh(v/5)+.5*(o.hp-initial.hp)/max(1,o.max_hp)+.15*(o.floor-initial.floor)+.2*(o.combats_won-initial.combats_won)
     continue
    ident='root' if not depth else key(o)
    node=tables.setdefault(ident,[[float(pr[j]),0,0.] for j in range(o.num_actions)])
    visits=sum(x[1] for x in node)
    def puct(j):
     prior,n,total=node[j]
     return total/max(n,1)+1.3*prior*math.sqrt(visits+1)/(n+1)
    pick=max(range(len(node)),key=puct)
    if depth==0 and start+i<len(node):pick=start+i
    node[pick][1]+=1
    trail[i].append(node[pick]);actions[i]=pick;lines[i].append(desc(o,pick))
    if o.cand_ints[pick,0]==1:rounds[i]+=1
   if not actions:break
   frames=pool.request(actions);rolled+=len(actions)
  for i in ids:
   for entry in trail[i]:entry[2]+=reward[i]
   paths.append((reward[i],rounds[i],lines[i]))
 root=tables['root']
 return dict(mode='PUCT',game=C.GAME,seed=seed,history=prefix,samples=steps,horizon=horizon,sim_actions=rolled,nodes=len(tables),
   choices=[dict(label=desc(initial,i),prior=p,visits=n,utility=(total/n if n else None)) for i,(p,n,total) in enumerate(root)],
   example=max(paths),max_turns=max(x[1] for x in paths))

