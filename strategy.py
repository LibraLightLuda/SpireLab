import core as C, math
from collections import Counter
from functools import lru_cache
@lru_cache
def catalog():
 return {e['id']:e for e in C.read(C.OLD/'engine/catalog/v0.111.0/catalog.json')['entities']}
def role(e):
 s=' '.join(e.get('signature',[]));v=e.get('vars',{})
 roles=set()
 if e.get('type')=='Attack':roles.add('공격')
 if 'Block' in v or 'GainBlock' in s:roles.add('방어')
 if 'CardPileCmd.Draw' in s:roles.add('드로우')
 if 'GainEnergy' in s or 'Energy' in v:roles.add('에너지')
 if e.get('type')=='Power' or 'StrengthPower' in v:roles.add('성장')
 if e.get('target')=='AllEnemies':roles.add('광역')
 for tag,word in [('EXHAUST','소멸'),('POISON','독'),('LIGHTNING','번개'),('FROST','냉기'),('SHIV','단도'),('DISCARD','버리기'),('SUMMON','소환'),('STAR_POWER','별')]:
  if tag in (s+e['key']).upper():roles.add(word)
 return roles
def explain(o,first,names):
 db=catalog();deck=[int(id) for k,id,z,*_ in o.tok_ints if k==4 and z==7]
 relics=[db.get(id,{}) for k,id,z,*_ in o.tok_ints if k==5 and z==1]
 n=int(o.tok_feats[0,12]);a=int(o.cand_ints[first,1]);extra=[]
 if deck:
  c=Counter(t for key in deck if key in db for t in role(db[key]))
  extra.append('   '.join(t+' '+str(c[t]) for t in ['공격','방어','드로우','에너지','성장']))
  if c['방어']*4<n:extra.append('방어 카드 비중이 낮아 집중 공격에 취약할 수 있습니다.')
  elif c['드로우']*7<n and n>14:extra.append('드로우가 적어 핵심 카드가 늦게 잡힐 수 있습니다.')
  elif not c['광역']:extra.append('다수의 적에게 쓸 광역 공격을 고려하세요.')
  elif not c['성장']:extra.append('장기전에 대비할 성장 수단을 고려하세요.')
  if a>=0 and o.tok_ints[a,0]==4:
   key=o.tok_ints[a,1];e=db.get(key)
   if e:
    tags=role(e);overlap=[t for t in tags if c[t] and t not in ['공격','방어','성장','드로우','광역','에너지']]
    extra.append(' · '.join(sorted(tags))+'  /  동일 카드 '+str(deck.count(key))+'장')
    if overlap:extra.append('덱과 공유하는 효과   '+' · '.join(sorted(overlap)))
    def link(r):
     if '공격' in tags and r.get('key') in ('RELIC.KUNAI','RELIC.SHURIKEN','RELIC.ORNAMENTAL_FAN'):return True
     return bool(set(r.get('signature',[])).intersection(s for s in e.get('signature',[]) if s.startswith('ref:POWER.')))
    matches=[names.get(r['key'].split('.')[-1],r['key'].split('.')[-1]) for r in relics if link(r)]
    if matches:extra.append('연관 유물 후보   '+', '.join(matches[:3]))
  if o.decision==3 and o.cand_ints[first,0]==8:extra.append(f'현재 {n}장 유지 시 기존 핵심 카드의 드로우 비중 보존')
 if not o.in_combat and o.bosses[0] in db:
  boss=db[o.bosses[0]]['key'].split('.')[-1];extra.append('막 보스   '+names.get(boss,boss))
 return extra
def sequence(o,first):
 # Only chain independent basic hand cards. Every new observation invalidates this preview.
 if o.decision!=1 or o.cand_ints[first,0]!=2:return [int(first)],''
 db=catalog();energy=int(o.tok_feats[0,6])
 foes={i:float(f[0]+f[2]) for i,((k,id,z,*_),f) in enumerate(zip(o.tok_ints,o.tok_feats)) if k==2 and z==2 and f[3]}
 if not foes:return [int(first)],''
 threats={i:float(o.tok_feats[i,8]) for i in foes}
 moves=[(t,f) for (k,_,z,t,_),f in zip(o.tok_ints,o.tok_feats) if k==10 and z==2 and f[0]==1]
 future=sum(float(f[1]*f[6]) for t,f in moves if t in foes)
 text=f'적 의도 합계 {sum(threats.values()):g}'+(f'  ·  다음 턴 알려진 공격 가중합 {future:.1f}' if moves else '')
 candidates=[]
 for j,(kind,a,b,_,_) in enumerate(o.cand_ints):
  if kind!=2 or a<0:continue
  f=o.tok_feats[a];e=db.get(o.tok_ints[a,1],{})
  if not e.get('key','').startswith(('CARD.STRIKE_','CARD.DEFEND_')) or f[1] or f[2]>0:continue
  if b>=0 and b not in foes:continue
  candidates.append((j,a,b,max(0,int(f[0])),float(o.cand_feats[j,6]),float(o.cand_feats[j,8])))
 if not any(j==first for j,*_ in candidates):return [int(first)],text
 block=max([float(f[2]) for (k,_,z,*_),f in zip(o.tok_ints,o.tok_feats) if k==2 and z==1 and f[5]]+[0.])
 beam=[(-1e9,[],set(),energy,foes,block)];best=beam[0]
 for depth in range(5):
  more=[]
  for _,line,used,en,hp,guard in beam:
   for j,a,b,cost,dmg,bg in candidates:
    if (not depth and j!=first) or cost>en or a in used or (b in hp and hp[b]<=0):continue
    left=hp.copy()
    if b in hp:left[b]=max(0,hp[b]-dmg)
    loss=max(0,sum(threats[t] for t in left if left[t]>0)-guard-bg)
    score=-2.5*loss-sum(left.values())-.7*sum(float(f[1]*f[6]) for t,f in moves if left.get(t,0)>0)
    entry=(score,line+[int(j)],used|{a},en-cost,left,guard+bg)
    if score>best[0]:best=entry
    if any(left.values()):more.append(entry)
  beam=sorted(more,key=lambda x:-x[0])[:10]
  if not beam:break
 return best[1] or [int(first)],text


def finishing_line(o, probabilities):
 """Shortest visible direct-damage line. Never spend a potion to shorten a card line."""
 if o.decision != 1:
  return []
 foes = {i:float(f[0]+f[2]) for i,((kind,_,zone,*_),f) in enumerate(zip(o.tok_ints,o.tok_feats))
         if kind == 2 and zone == 2 and f[3]}
 if not foes or any(not o.tok_feats[i,4] for i in foes):
  return []
 db = catalog()
 for kind,key,zone,*_ in o.tok_ints:
  if kind==3 and zone==2:
   hooks=db.get(key,{}).get('signature',[])
   if 'hook:ShouldStopCombatFromEnding' in hooks or 'hook:ShouldDie' in hooks:
    return []
 attacks = [i for i,(kind,*_) in enumerate(o.cand_ints) if kind == 2]
 attacks.sort(key=lambda i:-float(probabilities[i]))
 for i in attacks:
  if o.cand_feats[i,7] >= len(foes):
   return [i]
 # Each preview is for the current state. Avoid chaining effects with damage caps,
 # random hits, discards, variable costs or a changing attack multiplier.
 unsafe = ('INTANGIBLE','BUFFER','THORNS','CURL_UP','FLIGHT','HARDENED','INVINCIBLE',
           'PLATED_ARMOR','SLOW','PEN_NIB','DOUBLE_DAMAGE','VIGOR','DUPLICATION','ART_OF_WAR_POWER')
 for kind,key,*_ in o.tok_ints:
  if kind in (3,5) and any(word in db.get(key,{}).get('key','') for word in unsafe):
   return []
 options=[]
 for i in attacks:
  _,source,target,*_=map(int,o.cand_ints[i])
  if source<0 or target not in foes:continue
  f=o.tok_feats[source]
  preview=o.cand_feats[i]
  card=db.get(o.tok_ints[source,1],{})
  stats=card.get('vars',{})
  if (f[0]<0 or f[1] or f[2]>0 or f[13] or f[14] or preview[6]<=0 or
      card.get('target')!='AnyEnemy' or 'Damage' not in stats or
      set(stats)-{'Damage','Cards','VulnerablePower','WeakPower','Block'} or
      any('Discard' in x or 'Exhaust' in x or 'LoseHp' in x for x in card.get('signature',[]))):
   continue
  damage=float(preview[6])
  if damage>=foes[target] and not preview[7]:continue
  options.append((i,source,target,int(f[0]),damage))
 # Increasing indices enumerate each combination once. Source ids prevent reuse.
 energy=int(o.tok_feats[0,6])
 frontier=[(0,(),set(),energy,foes)]
 for depth in range(5):
  pending=[]
  for start,line,used,left,health in frontier:
   for n in range(start,len(options)):
    i,source,target,cost,damage=options[n]
    if source in used or cost>left or health[target]<=0:continue
    hp=health.copy()
    hp[target]-=damage
    path=line+(i,)
    if max(hp.values())<=0:return list(path)
    if depth<4 and len(pending)<1500:
     pending.append((n+1,path,used|{source},left-cost,hp))
  if not pending:break
  frontier=pending
 return []

def map_branches(o):
 moves=[i for i,(kind,*_) in enumerate(o.cand_ints) if kind==15]
 if not moves:return {}
 def column(i):
  source=int(o.cand_ints[i,1])
  return o.tok_feats[source,1] if source>=0 else i
 moves.sort(key=column)
 branches={1:['유일한 길'],2:['왼쪽','오른쪽'],3:['왼쪽','가운데','오른쪽']}
 labels=branches.get(len(moves),[f'왼쪽에서 {n+1}번째' for n in range(len(moves))])
 return dict(zip(moves,labels))

def upgrade_hint(o,i):
 kind,a,b,*_=map(int,o.cand_ints[i])
 if kind!=5 or min(a,b)<0 or o.tok_ints[b,2]!=12:return ''
 old,new=o.tok_feats[a],o.tok_feats[b]
 changes=[]
 for field,label in ((0,'비용'),(2,'별'),(5,'피해'),(6,'방어'),(7,'효과'),(8,'추가 효과')):
  if old[field]!=new[field] and min(old[field],new[field])>=0:
   changes.append(f'{label} {old[field]:g}→{new[field]:g}')
 for field,label in ((10,'보존'),(11,'소멸'),(15,'선천성')):
  if old[field]!=new[field]:
   changes.append(label+(' 추가' if new[field] else ' 제거'))
 return '   '.join(changes[:3]) or '강화 미리보기에서 카드 효과 확인'

def potion_to_free_slot(o):
 if o.decision!=5 or 4 not in o.cand_ints[:,0]:return None
 for i,(kind,j,*_) in enumerate(o.cand_ints):
  if kind!=3 or j<0:continue
  potion=catalog().get(o.tok_ints[j,1],{})
  healing=potion.get('vars',{}).get('HealPercent',0)
  if potion.get('key')=='POTION.FRUIT_JUICE' or (potion.get('key')=='POTION.BLOOD_POTION'
      and healing and o.max_hp-o.hp>=math.ceil(o.max_hp*healing/100)):
   return i
 return None

def potion_advice(o,probabilities,first,finish,name,action):
 # Compare the actions that resolve the potion decision, independent of gold/card priority.
 kinds=o.cand_ints[:,0]
 offered=[j for j,(k,_,zone,*_) in enumerate(o.tok_ints) if k==6 and zone==8]
 def item(j):
  return f'{int(o.tok_feats[j,0])+1}번 {name(j)}'
 def best(indices):
  return max(indices,key=lambda i:float(probabilities[i]))
 uses=[i for i,k in enumerate(kinds) if k==3]
 if o.decision==5 and offered:
  takes=[i for i,(_,a,*_) in enumerate(o.cand_ints) if kinds[i]==10 and a in offered]
  drops=[i for i,k in enumerate(kinds) if k==4]
  leave=[i for i,k in enumerate(kinds) if k==11]
  if takes:
   j=best(takes)
   skip=leave and probabilities[leave[0]]>probabilities[j]
   return '포션 보상 · '+name(o.cand_ints[j,1])+(' 건너뛰기' if skip else ' 받기')
  reward=' / '.join(name(i) for i in offered[:2])
  if not drops and not uses:return '포션 교체 불가 · '+reward
  choice=potion_to_free_slot(o)
  if choice is not None:
   j=o.cand_ints[choice,1]
   return f'{item(j)} 사용 → '+(reward+' 받기' if len(offered)==1 else '보상 다시 비교')
  choice=best(drops+uses+leave)
  if kinds[choice]==11 or (leave and probabilities[choice]<=probabilities[leave[0]]):
   return f'기존 포션 유지 · {reward} 건너뛰기'
  j=o.cand_ints[choice,1]
  verb='사용' if kinds[choice]==3 else '버리기'
  if len(offered)>1:return f'{item(j)} {verb} 후 보상 다시 비교'
  return f'{item(j)} {verb} → {reward} 받기'
 if o.decision!=1 or not uses:return ''
 if finish:return '포션 보류 · 손패로 마무리 예상'
 turn=next((i for i,k in enumerate(kinds) if k==1),None)
 loss=float(o.cand_feats[turn,10]) if turn is not None else 0
 guard=min(uses,key=lambda i:o.cand_feats[i,10])
 after=float(o.cand_feats[guard,10])
 if after<loss and loss>=o.hp>after:
  return f'생존 후보 · {name(o.cand_ints[guard,1])} 사용 시 손실 {loss:g}→{after:g}'
 if first in uses:return '지금 사용 · '+action(first).removeprefix('포션 사용 · ')
 if after<loss and first==turn:return f'턴 종료 전 {name(o.cand_ints[guard,1])} · 손실 {loss:g}→{after:g}'
 j=o.cand_ints[best(uses),1]
 key=catalog().get(o.tok_ints[j,1],{}).get('key','')
 timing={'ENERGY_POTION':'에너지 부족 시','SWIFT_POTION':'손패가 적을 때',
         'DUPLICATOR':'핵심 카드 직전','FLEX_POTION':'연속 공격 직전',
         'VULNERABLE_POTION':'집중 공격 직전','WEAK_POTION':'강한 공격 직전',
         'BLOCK_POTION':'방어가 부족한 턴','GHOST_IN_A_JAR':'큰 피해 직전',
         'FIRE_POTION':'위험한 적 처치 시','BLOOD_POTION':'회복량만큼 HP가 비면'}
 when=timing.get(key.partition('.')[2],'다음 행동 후 재평가')
 return f'{name(j)} 보류 · {when}'
