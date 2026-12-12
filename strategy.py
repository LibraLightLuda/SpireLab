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

