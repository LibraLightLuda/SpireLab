"""Matched-seed deck tests on a visible boss. No current-run RNG or save access."""
import core as C,overlay,sys,os,json,time,hashlib,argparse
def fight(pool,m,char,o,deck,n,boss):
 wins=hp=turns=actions=0
 for start in range(0,n,pool.n):
  req={}
  for i in range(min(pool.n,n-start)):
   spec=dict(character=char,ascension=pool.asc,act=o.act,seed='DECK'+str(start+i),encounter=boss,
       deck=deck,hp=o.hp,maxHp=o.max_hp,gold=o.gold)
   req[i]=dict(op='reset',mode='combat',spec=spec,labels=False,privileged=False,loop_cut=True,stall_turns=20)
  frames=pool.request(req)
  while frames:
   if C.Path('STOP').exists():raise InterruptedError()
   obs={i:C.parse(f) for i,f in frames.items()}
   for i,q in list(obs.items()):
    if q.steps>2500 or q.stuck:raise RuntimeError('전투 중단')
    if q.done:
     wins+=int(q.victory);hp+=max(0,q.hp) if q.victory else 0;actions+=q.steps;del obs[i]
   if not obs:break
   acts,_,_=C.infer(m,list(obs.values()))
   frames=pool.request(dict(zip(obs,acts)))
 return dict(w=wins,n=n,ci=C.wilson(wins,n),hp=hp/n,actions=actions)
def compare(char,source,n,workers):
 C.init(char,'auto',2,.38);path=C.active(char);m,_=C.load(path)
 raw=source.read_bytes();o=C.parse(raw)
 if not o.bosses[0] or o.in_combat or o.header[0]!=C.VERS[char] or overlay.VOC[o.tok_ints[0,1]]!='CHARACTER.'+char:raise ValueError('선택한 캐릭터의 전투 외 관측이 필요합니다.')
 boss=overlay.VOC[o.bosses[0]]
 def card(j):return dict(id=overlay.VOC[o.tok_ints[j,1]].split('.')[-1],upgrades=int(o.tok_feats[j,3]))
 deck=[card(j) for j,(k,_,z,*_) in enumerate(o.tok_ints) if k==4 and z==7]
 if len(deck)!=int(o.tok_feats[0,12]) or any(x['id']=='<unk>' for x in deck):raise ValueError('전체 덱을 확인할 수 없습니다.')
 options=[('현재 덱 유지',deck)]
 for i,(k,j,*_) in enumerate(o.cand_ints):
  if k==7 and j>=0:options.append((overlay.desc(o,i),deck+[card(j)]))
 result=dict(boss=boss,char=char,asc=int(o.tok_feats[0,2]),hp=o.hp,deck=len(deck),sha=C.digest(path),frame=hashlib.sha256(raw).hexdigest(),results=[])
 with C.Pool(workers,result['asc']) as pool:
  for label,cards in options:
   item=fight(pool,m,char,o,cards,n,boss);item['label']=label
   result['results'].append(item);print(label,item,flush=True)
   C.write(C.home(char)/'boss.json',result)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('character',choices=C.FILES);p.add_argument('source');p.add_argument('--samples',type=int,default=8);p.add_argument('--workers',type=int,default=4)
 a=p.parse_args()
 if min(a.samples,a.workers)<=0:raise ValueError()
 if a.source=='live':
  x=C.read(overlay.LIVE/'current.json',{})
  if x.get('status')!='ok' or time.time()-x['at']/1000>2:raise RuntimeError('실시간 보상 화면을 먼저 여세요.')
  f=overlay.LIVE/'live.bin'
 elif a.source=='example':f=C.home(a.character)/'example-3.bin'
 else:f=C.Path(a.source)
 C.Path('STOP').unlink(missing_ok=True)
 compare(a.character,f,a.samples,a.workers)

