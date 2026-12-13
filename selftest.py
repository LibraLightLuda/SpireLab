import queue,threading,time,tempfile,hashlib
import core as C,overlay,saves
from pathlib import Path
def test_coop(character):
 """Read the mod's real serialized probe frames in each model's own process."""
 C.init(character,'cpu',2)
 model,_=C.load(C.active(character))
 names=['IRONCLAD','SILENT','DEFECT','NECROBINDER']
 if character=='REGENT':names[2]='REGENT'
 for size in range(1,5):
  if character not in names[:size] or (character=='REGENT' and size!=3) or (character=='DEFECT' and size==3):
   continue
  raw=Path(f'pathcheck/coop-{size}-{character}.bin').read_bytes()
  o=C.parse(raw)
  fb={'sha':'test'}
  head,stage,rows,_=overlay.analyze(model,raw,fb)
  assert stage=='전투' and rows and all(0<=i<o.num_actions for i in fb['order'])
  if size==1:
   assert not fb['panel']['party']
   continue
  tag=f'{names.index(character)+1}P/{size}인'
  assert head.startswith(tag) and fb['panel']['party']==tag
  assert fb['estimate']=='협동 · 내 행동 기준'
  if character=='SILENT':
   labels=[overlay.desc(o,i) for i in range(o.num_actions)]
   assert any('부양' in label and '1P 아이언클래드' in label for label in labels)
   assert any('포션' in label and '→  나' in label for label in labels)
   assert not any('부양' in label and ('→  나' in label or '골골이' in label) for label in labels)
   assert any('아군 방어' in hint for _,_,hint in rows)
  print('PASS',character,tag,rows[0][0])

def test_event_and_setup():
 import numpy as np
 from types import SimpleNamespace
 import strategy as s
 key='THE_FUTURE_OF_POTIONS.pages.INITIAL.options.POTION'
 event=SimpleNamespace(labels=[key]*3,extra={'events':{}})
 for i,(potion,kind) in enumerate([('취약 포션','공격'),('화염 포션','스킬'),('폭발성 앰플','스킬')]):
  event.extra['events'][str(i)]=dict(button=i+1,title='일반 포션을 삽입한다',
   description=f'[gold]{potion}[/gold]을(를) 잃습니다. [gold]강화[/gold]된 [gold]일반 {kind}[/gold] 카드를 얻습니다.')
  label,hint=overlay.event_option(event,i)
  assert label==f'화면 {i+1}번 · {potion} 교환' and '일반 '+kind in hint and '3장' in hint
 event.cand_ints=np.array([[12]]*3)
 assert '화면 3번' in overlay.event_tips(event,2)[0] and '화염' in overlay.event_tips(event,2)[1]
 event.extra={'events':{'0':dict(button=4,title='{Rarity}',description='{Gold:diff()}')}}
 assert '{' not in str(overlay.event_option(event,0)) and '4번' in overlay.event_option(event,0)[0]
 event.extra={}
 assert '{' not in str(overlay.event_option(event,0))
 ids={e['key']:k for k,e in s.catalog().items()}
 assert all('CARD.'+k in ids for k in set(s.TRIGGERS)|s.DRAWS|set(s.GROWTH)|s.GENERATORS)
 def turn(keys,energy=3,loss=0,stock=4):
  n=len(keys)
  o=SimpleNamespace(decision=1,hp=60,extra={},tok_ints=np.zeros((n+stock+2,5),dtype=int),
    tok_feats=np.zeros((n+stock+2,20)),cand_ints=np.zeros((n+1,5),dtype=int),cand_feats=np.zeros((n+1,11)))
  o.tok_feats[0,6]=energy
  o.tok_ints[n+1,:3]=[2,0,2]
  o.tok_feats[n+1,[0,3,4,8]]=[90,1,1,loss]
  o.tok_ints[n+2:,:3]=[4,ids['CARD.SHIV'],4]
  o.cand_feats[:,10]=loss
  o.cand_ints[n,:3]=[1,-1,-1]
  for i,key in enumerate(keys):
   j=i+1
   card=s.catalog()[ids['CARD.'+key]]
   o.tok_ints[j,:3]=[4,card['id'],3]
   o.tok_feats[j,0]=card['cost']
   o.cand_ints[i,:3]=[2,j,n+1 if card['type']=='Attack' else -1]
   o.cand_feats[i,6]=card['vars'].get('Damage',0)
   o.cand_feats[i,8]=card['vars'].get('Block',0)
   o.cand_feats[i,10]=max(0,loss-o.cand_feats[i,8])
   if card['cost']>energy and card['type']=='Power':
    o.extra.setdefault('energyOnly',[]).append(i)
  if any(o.tok_feats[1:n+1,0]>energy):
   keep=[i for i in range(n) if o.tok_feats[i+1,0]<=energy]+[n]
   o.cand_ints=o.cand_ints[keep]
   o.cand_feats=o.cand_feats[keep]
  return o
 def plan(o):
  p=np.zeros(len(o.cand_ints));p[0]=.96;p[-1]=.04
  q,order,why=s.combo_priority(o,p,0)
  if not order:q,order,why=s.energy_plan(o,p,0,lambda j:overlay.token_name(o,j))
  if order:q,order,why=s.draw_priority(o,q,order,why)
  assert abs(q.sum()-1)<1e-6 and min(q)>=0 and p[0]==.96
  assert not order or order[0]==q.argmax()
  return order,why
 for k in ('DEMON_FORM','ETERNAL_ARMOR','PYRE'):
  cards=['STRIKE_IRONCLAD','LUMINESCE',k]
  assert plan(turn(cards,3))[0]==[2]
  assert plan(turn(cards,1))[0]==[1]
  assert not plan(turn(cards,1,9))[0]
  o=turn(cards,1);o.extra={}
  assert not plan(o)[0]
  o=turn(cards,3);o.tok_feats[4,0]=10
  assert not plan(o)[0]
 for buff in ('INFLAME','ONE_TWO_PUNCH','BASH','RAGE'):
  assert plan(turn(['STRIKE_IRONCLAD',buff],4,8))[0]==[1,0],buff
 assert not plan(turn(['STRIKE_IRONCLAD','RAGE'],4,0))[0]
 o=turn(['STRIKE_IRONCLAD','RAGE'],3,7)
 o.tok_feats[1:3,2]=1
 o.tok_feats[0,8]=1
 assert not plan(o)[0]
 o.tok_feats[0,8]=2
 assert plan(o)[0]==[1,0]
 o=turn(['STRIKE_IRONCLAD','LUMINESCE','DEMON_FORM'],0)
 assert not plan(o)[0]
 o.tok_feats[2,3]=1
 assert plan(o)[0]==[0]
 assert not plan(turn(['STRIKE_IRONCLAD','BASH'],2,0))[0]
 o=turn(['STRIKE_IRONCLAD','BASH'],4)
 o.cand_ints[0,2]=4
 assert not plan(o)[0]
 cards=['STRIKE_IRONCLAD','RAGE','SHRUG_IT_OFF']
 assert plan(turn(cards,3,7))[0]==[2]
 assert plan(turn(cards,1,7))[0]==[1,0]
 assert plan(turn(cards,3,7,0))[0]==[1,0]
 o=turn(cards,3,7);o.tok_ints[-1,:3]=[3,ids['POWER.NO_DRAW_POWER'],1]
 assert plan(o)[0]==[1,0]
 assert plan(turn(['STRIKE_IRONCLAD','RAGE','POMMEL_STRIKE'],3,7))[0]==[1,2]
 assert plan(turn(['STRIKE_IRONCLAD','RAGE','POMMEL_STRIKE'],1,7))[0]==[1,0]
 assert plan(turn(['STRIKE_IRONCLAD','AFTERIMAGE','BACKFLIP'],4,7))[0][0]==1
 assert plan(turn(['STRIKE_IRONCLAD','DEMON_FORM','SKIM'],5))[0]==[2]
 assert plan(turn(['STRIKE_IRONCLAD','DEMON_FORM','SKIM'],3))[0]==[1]
 assert plan(turn(['STRIKE_IRONCLAD','PYRE','ADRENALINE'],2))[0]==[2]
 print('event buttons, power timing, energy-only locks, draw budget and trigger order passed')

def test_order():
 import numpy as np
 from types import SimpleNamespace
 import strategy as s
 ids={e['key']:k for k,e in s.catalog().items()}
 # Reconstruct the visible hand and rounded overlay weights from the 7-energy turn.
 o=SimpleNamespace(decision=1,hp=82,tok_ints=np.zeros((7,5),dtype=int),
  tok_feats=np.zeros((7,20)),cand_ints=np.array([[2,1,-1],[2,2,-1],[2,3,6],
  [3,-1,-1],[2,4,6],[2,5,6],[1,-1,-1]]),cand_feats=np.zeros((7,11)))
 for j,key in enumerate(('BACKFLIP','AFTERIMAGE','SNAKEBITE','SNAKEBITE','MALAISE'),1):
  o.tok_ints[j,:3]=[4,ids['CARD.'+key],3]
 o.tok_feats[0,6]=7
 o.tok_feats[1:6,0]=[1,1,2,2,0]
 o.tok_feats[5,1]=1
 o.tok_feats[2,7]=1
 o.cand_feats[0,8]=7
 o.cand_feats[1:,10]=7
 p=np.array([.521,.236,.158,.075,.010,0,0])
 def plan():return s.combo_priority(o,p,0)
 q,order,why=plan()
 assert order==[1,0] and q.argmax()==1 and '방어 1' in why and abs(sum(q)-1)<1e-6
 assert p[0]==.521 and all(p[2:]==q[2:])
 same,ordered,_=s.combo_priority(o,q,1)
 assert ordered==[1,0] and np.array_equal(q,same)
 o.tok_feats[0,6]=1
 assert not plan()[1]
 o.tok_feats[0,6]=2
 assert plan()[1]==[1,0]
 o.cand_feats[0,10]=4
 assert not plan()[1]
 o.tok_feats[0,6]=7
 o.cand_feats[0,10]=0
 for field in (1,2,14):
  o.tok_feats[1,field]=1
  assert not plan()[1]
  o.tok_feats[1,field]=0
 o.tok_ints[6,:3]=[3,ids['POWER.RINGING_POWER'],1]
 assert not plan()[1]
 o.tok_ints[6,:3]=[2,0,2]
 o.cand_feats[0,7]=1
 assert not plan()[1]
 o.cand_feats[0,7]=0
 for setup in ('FOOTWORK','JUGGERNAUT','INFLAME','RAGE','ACCURACY'):
  o.tok_ints[2,1]=ids['CARD.'+setup]
  assert bool(plan()[1])==(setup in ('FOOTWORK','JUGGERNAUT'))
 o.tok_ints[1,1]=ids['CARD.SHIV']
 o.cand_ints[0,2]=6
 o.cand_feats[0,8]=0
 o.cand_feats[0,6]=4
 for setup in ('INFLAME','RAGE','ACCURACY','ENVENOM'):
  o.tok_ints[2,1]=ids['CARD.'+setup]
  assert plan()[1]==[1,0]
 print('combo ordering, energy, X, star, affliction, limits, kill priority and triggers passed')

def test_body_slam():
 """Stress the overlay with a policy assigning 100% to an unprepared slam."""
 from unittest.mock import patch
 import strategy as s
 C.init('IRONCLAD','cpu',2)
 with C.Pool(1,0,True) as pool:
  for relics,upgrade in [([],0),([],1),(['ANCHOR'],0),(['VAJRA'],0)]:
   spec=dict(character='IRONCLAD',seed='RAGE1',act=2,ascension=0,encounter='AEONGLASS_BOSS',
             maxHp=80,hp=80,gold=159,relics=relics,potions=[],
             deck=[dict(id=n,upgrades=upgrade if n=='BODY_SLAM' else 0)
                   for n in ('BODY_SLAM','DEFEND_IRONCLAD','STRIKE_IRONCLAD','SHRUG_IT_OFF','IMPERVIOUS')])
   raw=pool.request({0:dict(op='reset',mode='combat',spec=spec,labels=True,privileged=False)})[0]
   o=C.parse(bytearray(raw))
   hand={overlay.VOC[o.tok_ints[src,1]][5:]:i for i,(kind,src,*_) in enumerate(o.cand_ints) if kind==2}
   slam=hand['BODY_SLAM']
   base=o.cand_feats[slam,6]
   p=C.np.zeros((1,o.num_actions))
   p[0,slam]=1
   def check():
    fb={'sha':'test'}
    with patch.object(C,'parse',return_value=o),patch.object(C,'infer',return_value=([slam],p,[0.])):
     _,_,rows,_=overlay.analyze(None,raw,fb)
    assert abs(sum(w for _,w,_ in rows)-1)<1e-5
    return fb['order']
   assert check()==[hand['IMPERVIOUS'],slam]
   nxt=C.parse(pool.request({0:hand['IMPERVIOUS']})[0])
   assert next(nxt.cand_feats[i,6] for i,(k,src,*_) in enumerate(nxt.cand_ints)
               if k==2 and overlay.VOC[nxt.tok_ints[src,1]]=='CARD.BODY_SLAM')==base+30
   o.tok_feats[0,6]=2-upgrade
   assert check()==[hand['SHRUG_IT_OFF'],slam]
   o.tok_feats[0,6]=1-upgrade
   if not relics:
    assert check()[0]!=slam
    old=o.cand_ints.copy()
    o.cand_ints[:,0]=0
    o.cand_ints[slam,0]=2
    o.cand_ints[-1,0]=1
    assert check()==[len(o.cand_ints)-1]
    o.cand_ints[:]=old
   else:
    o.cand_feats[slam,7]=1
    assert check()==[slam]
   print('PASS body slam',relics,upgrade,'damage',base,'->',base+30)

def test_rage_replay():
 import overlay as a
 from unittest.mock import patch

 C.init('IRONCLAD','cpu',2)
 with C.Pool(1,0,True) as pool:
  for draw in ('SHRUG_IT_OFF','POMMEL_STRIKE'):
   spec=dict(character='IRONCLAD',seed='RAGE1',act=2,ascension=0,encounter='AEONGLASS_BOSS',maxHp=80,hp=80,gold=159,relics=[],potions=[],deck=[dict(id=n,upgrades=0) for n in ['RAGE',draw,'STRIKE_IRONCLAD','DEFEND_IRONCLAD','STRIKE_IRONCLAD','DEFEND_IRONCLAD']])
   for n in range(1,16):
    spec['seed']='RAGE'+str(n)
    raw=pool.request({0:dict(op='reset',mode='combat',spec=spec,labels=True,privileged=False)})[0]
    o=C.parse(raw)
    hand={a.VOC[o.tok_ints[src,1]][5:]:i for i,(kind,src,*_) in enumerate(o.cand_ints) if kind==2}
    if {draw,'RAGE','STRIKE_IRONCLAD'}<=hand.keys():break
   assert {draw,'RAGE','STRIKE_IRONCLAD'}<=hand.keys()
   p=C.np.zeros((1,o.num_actions))
   first=hand['STRIKE_IRONCLAD']
   p[0,first]=.88;p[0,hand['RAGE']]=.02;p[0,hand[draw]]=.10
   fb={'sha':'test'}
   with patch.object(C,'infer',return_value=([first],p,[0.])):
    _,_,rows,_=a.analyze(None,raw,fb)
   print(fb['panel']['tips'],rows[0],fb['order'])
   assert fb['order'][0]==hand[draw if draw=='SHRUG_IT_OFF' else 'RAGE']
   if draw=='POMMEL_STRIKE':assert fb['order'][1]==hand[draw]
   nextframe=pool.request({0:fb['order'][0]})[0]
   nexto=C.parse(nextframe)
   assert nexto.tok_feats[0,6]==(2 if draw=='SHRUG_IT_OFF' else 3)

def test_order_replay():
 """Run separately with --combo so protocol versions stay isolated from Ironclad."""
 from unittest.mock import patch
 C.init('SILENT','cpu',2)
 def find(o,key):
  return next(i for i,(kind,src,*_) in enumerate(o.cand_ints)
              if kind in (2,3) and src>=0 and overlay.VOC[o.tok_ints[src,1]]==key)
 def block(o):
  return next(int(f[2]) for (k,_,z,*_),f in zip(o.tok_ints,o.tok_feats)
              if k==2 and z==1 and f[5])
 with C.Pool(1,0,True) as pool:
  for starter in ('AFTERIMAGE','FOOTWORK'):
   cards=('SNAKEBITE','SNAKEBITE','MALAISE','BACKFLIP',starter)
   potions=['ENERGY_POTION','ENERGY_POTION','DEXTERITY_POTION']
   spec=dict(character='SILENT',seed='BACKFLIP7',act=2,ascension=0,encounter='AEONGLASS_BOSS',
             maxHp=90,hp=82,gold=42,relics=['ANCHOR'],potions=potions,
             deck=[dict(id=name,upgrades=int(i in (0,2))) for i,name in enumerate(cards)])
   results=[]
   for reverse in (False,True):
    raw=pool.request({0:dict(op='reset',mode='combat',spec=spec,labels=True,privileged=False)})[0]
    for name in potions:
     raw=pool.request({0:find(C.parse(raw),'POTION.'+name)})[0]
    o=C.parse(raw)
    assert o.tok_feats[0,6]==7
    before,after='CARD.'+starter,'CARD.BACKFLIP'
    if not reverse:
     # Force the draw-first policy to verify the entire overlay correction path.
     p=C.np.zeros((1,o.num_actions))
     p[0,find(o,after)]=.521
     p[0,find(o,before)]=.236
     p[0,find(o,'CARD.SNAKEBITE')]=.243
     fb={'sha':'test'}
     with patch.object(C,'infer',return_value=([find(o,after)],p,[0.])):
      overlay.analyze(None,raw,fb)
     assert fb['order']==[find(o,before),find(o,after)]
     assert fb['panel']['plays'][1]=='공중제비' and '2/7' in fb['panel']['rows'][0]['hint']
    for key in ([after,before] if reverse else [before,after]):
     raw=pool.request({0:find(C.parse(raw),key)})[0]
    results.append(block(C.parse(raw)))
   print(starter,'first vs second',results)
   assert results[0]-results[1]==(1 if starter=='AFTERIMAGE' else 2)

def test_advice():
 import numpy as np
 from types import SimpleNamespace
 import strategy as s
 ids={e['key']:k for k,e in s.catalog().items()}
 o=SimpleNamespace(decision=1,tok_ints=np.array([
  [4,ids['CARD.DEFEND_SILENT'],3],[4,ids['CARD.STRIKE_SILENT'],3],
  [3,ids['POWER.DEXTERITY_POWER'],1]]),tok_feats=np.zeros((3,19)),
  cand_ints=np.array([[2,0],[2,1],[1,-1]]),cand_feats=np.zeros((3,11)))
 o.cand_feats[0,8]=17
 o.cand_feats[1,6]=6
 p=np.array([.93,.06,.01])
 q,changed=s.guard_priority(o,p)
 assert changed and q.argmax()==1 and abs(sum(q)-1)<1e-6 and p[0]==.93
 for i in (1,2):
  o.cand_feats[i,10]=4
  assert not s.guard_priority(o,p)[1]
  o.cand_feats[i,10]=0
 for power,zone,expected in [('THORNS',1,True),('THORNS',2,False),('BLUR',1,False)]:
  o.tok_ints[2,1:]=[ids['POWER.'+power+'_POWER'],zone]
  assert s.guard_priority(o,p)[1]==expected
 o.tok_ints[2,1]=ids['POWER.DEXTERITY_POWER']
 for card in ('BACKFLIP','DODGE_AND_ROLL','LEG_SWEEP'):
  o.tok_ints[0,1]=ids['CARD.'+card]
  assert not s.guard_priority(o,p)[1]

 rooms=['Monster','Unknown','Shop','RestSite','Elite']
 o=SimpleNamespace(hp=15,max_hp=70,gold=10,tok_ints=np.full((5,1),8),
  tok_feats=np.zeros((5,19)),cand_ints=np.array([[15,2],[15,1]]))
 o.tok_feats[:,:2]=[(1,1),(2,0),(2,2),(3,0),(3,2)]
 o.tok_feats[0,6:8]=[1,3]
 o.tok_feats[1,6]=1
 o.tok_feats[2,6]=3
 def routes():
  return s.route_advice(o,[.5,.5],s.map_branches(o),rooms.__getitem__,rooms.__getitem__)
 move,tips,rows=routes()
 assert move==1 and 'RestSite' in rows[0][2] and rows[0][0]=='왼쪽 · Unknown'
 assert len(rows)==2 and abs(sum(r[1] for r in rows)-1)<1e-6
 o.gold=300
 o.hp=70
 assert routes()[0]==0
 o.cand_ints=np.array([[15,0]])
 move,tips,rows=routes()
 assert move==0 and len(rows)==2 and '1칸' in tips[1]
 o.tok_feats[0,7]=0
 assert routes()[2][0][1] is None
 # The map opened over the rewards screen. Both branches meet in the same room.
 rooms[:]=['Monster','RestSite','Elite','Unknown','Shop']
 o.hp,o.max_hp,o.gold=50,80,140
 o.extra={'mapPreview':True}
 o.tok_feats[:]=0
 o.tok_feats[:,:2]=[(10,4),(11,3),(11,4),(12,4),(13,5)]
 o.tok_feats[0,4]=1
 o.tok_feats[0,6:8]=[4,5]
 o.tok_feats[1:3,6]=5
 o.tok_feats[3,6]=6
 o.cand_ints=np.array([[15,2],[15,1]])
 move,tips,rows=routes()
 assert move==1 and rows[0][0]=='왼쪽 위 · RestSite' and rows[1][0]=='바로 위 · Elite'
 assert '이동 가능해지면' in tips[0] and '두 길 모두' in tips[1]
 o.extra={}
 assert routes()[1][0]=='추천 경로 · 왼쪽 위 · RestSite'
 o.cand_ints=np.array([[11,-1,-1,0,0]])
 o.tok_ints=np.zeros((1,5),dtype=int)
 o.decision=5
 o.cand_feats=np.zeros((1,12))
 o.labels=[]
 assert overlay.desc(o,0)=='보상 수령 완료 · 지도 열기'
 o.cand_ints=np.array([[11,-1,-1,0,0],[10,2,-1,0,0]])
 assert overlay.desc(o,0)=='남은 보상 건너뛰기'
 print('guard, retaliation, utility, shop, future fork and forced path passed')

def test_copy(tmp):
 saves.root=tmp/'steam';saves.documents=lambda:tmp/'archives';saves.stopped=lambda:None
 slot=saves.root/'123'/'profile1';(slot/'saves').mkdir(parents=True)
 for f in ['current_run.save','progress.save']:(slot/'saves'/f).write_text('{}')
 (slot/'old.run').write_bytes(b'run')
 old=saves.hashes(slot);saves.copy_slot('123',1,2)
 assert saves.hashes(saves.root/'123/modded/profile2')==old
 try:saves.copy_slot('123',1,2)
 except ValueError:pass
 else:raise AssertionError('overwrite')
 archive=next(saves.documents().iterdir())
 saves.copy_slot('123',1,3,archive.name)
 assert saves.hashes(slot)==saves.hashes(saves.root/'123/modded/profile3')==old
 print('copy, restore to unused slot and overwrite guard passed')
def test_live(tmp):
 now=time.time()*1000
 assert overlay.storage_label(dict(at=now,storage='normal'))=='일반 세이브 · 원본'
 assert overlay.storage_label(dict(at=now,storage='modded'))=='모드 세이브'
 assert overlay.storage_label(dict(at=now-4000,storage='normal'))=='연결 대기'
 assert overlay.storage_label(dict(at=now))=='저장소 확인 중'
 source=overlay.LIVE/'live.bin';fallback=C.home('IRONCLAD')/'example-1.bin'
 if not source.exists():source=fallback
 raw=source.read_bytes()
 if int.from_bytes(raw[:4],'little')!=22:source=fallback;raw=source.read_bytes()
 overlay.LIVE=tmp;f=tmp/'live.bin';f.write_bytes(raw)
 stop=threading.Event();out=queue.Queue()
 def push(seq,wrong=False):
  C.write(tmp/'current.json',dict(status='ok',character='IRONCLAD',seq=seq,at=int(time.time()*1000),session='qa',hash='wrong' if wrong else hashlib.sha256(raw).hexdigest()))
 push(1)
 th=threading.Thread(target=overlay.worker,args=(out,None,stop),daemon=True);th.start()
 try:
  start=time.monotonic()
  while not (tmp/'advice.json').exists():
   push(1);time.sleep(.2)
   if time.monotonic()-start>40:raise TimeoutError(list(out.queue))
  response=C.read(tmp/'advice.json')
  assert response['seq']==1 and response['order'] and response['session']=='qa'
  _,stage,rows,_=list(out.queue)[-1][2]
  panel=response['panel']
  state=C.read(tmp/'current.json')
  assert overlay.live_display(state)[2][2][0][0]==rows[0][0]
  assert overlay.live_display(dict(state,session='other'))=='AI 분석 중'
  assert not (tmp/'watch').exists()
  assert panel['stage']==stage
  assert panel['rows']==[dict(name=name,probability=overlay.percent(p),hint=hint,spans=overlay.hint_spans(hint)) for name,p,hint in rows[:7 if stage=='지도' else 5]]
  hint='직접 피해 12   방어 5   턴 종료 시 손실 3 HP'
  spans=overlay.hint_spans(hint)
  assert ''.join(s['text'] for s in spans)==hint
  assert [s['color'] for s in spans if s['text'].isdigit()]==list(overlay.STAT_INK.values())
  assert not overlay.hint_spans('직접 피해 0   방어 0   턴 종료 시 손실 0 HP')
  expected=response['order'] if len(response['order'])>1 else []
  assert panel['plays']==[overlay.desc(C.parse(raw),i) for i in expected]
  sequence=response['order'];obs=C.parse(raw);assert not obs.tok_priv.any()
  print('verified source',source.name,obs.hp,obs.floor,sequence,'display',list(out.queue)[-1][2][2][:2])
  push(2,True);time.sleep(.6);assert C.read(tmp/'advice.json')['seq']==1
  push(2)
  deadline=time.monotonic()+10
  while C.read(tmp/'advice.json')['seq']!=2:
   if time.monotonic()>deadline:raise TimeoutError(list(out.queue)[-2:])
   time.sleep(.15)
   push(2)
  time.sleep(2.6);assert '대기' in list(out.queue)[-1]
  print('stale and mismatched frame rejection passed')
 finally:stop.set();th.join(timeout=5)
if __name__=='__main__':
 if '--coop' in C.sys.argv:
  test_coop(C.sys.argv[-1])
  raise SystemExit
 test_order()
 test_event_and_setup()
 if '--slam' in C.sys.argv:
  test_body_slam()
  raise SystemExit
 if '--rage' in C.sys.argv:
  test_rage_replay()
  raise SystemExit
 if '--combo' in C.sys.argv:
  test_order_replay()
  raise SystemExit
 test_advice()
 with tempfile.TemporaryDirectory() as d:test_copy(Path(d));test_live(Path(d))

