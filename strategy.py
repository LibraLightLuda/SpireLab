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
 covered=any(k==1 and preview[10]==0 for (k,*_),preview in zip(o.cand_ints,o.cand_feats))
 candidates=[]
 for j,(kind,a,b,_,_) in enumerate(o.cand_ints):
  if kind!=2 or a<0:continue
  f=o.tok_feats[a];e=db.get(o.tok_ints[a,1],{})
  if not e.get('key','').startswith(('CARD.STRIKE_','CARD.DEFEND_')) or f[1] or f[2]>0:continue
  if covered and j!=first and o.cand_feats[j,8]>0:continue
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

def guard_priority(o,probabilities):
 """Move wasted block weight to safe hits, keeping setup and synergistic plays."""
 if o.decision!=1:return probabilities,False
 end=next((i for i,k in enumerate(o.cand_ints[:,0]) if k==1),None)
 if end is None or o.cand_feats[end,10]!=0:return probabilities,False
 db=catalog()
 effects=set()
 hand=set()
 for kind,key,zone,*_ in o.tok_ints:
  if kind in (3,5):
   effect=db.get(key,{})
   if zone==2:
    if effect.get('key') in ('POWER.THORNS_POWER','POWER.SHARP_HIDE_POWER'):return probabilities,False
    continue
   effects.add(effect.get('key',''))
   hooks=effect.get('signature',())
   if zone==1 and ('hook:ShouldClearBlock' in hooks or 'hook:AfterBlockGained' in hooks):
    return probabilities,False
  if kind==4 and zone==3:hand.add(db.get(key,{}).get('key',''))
 if effects & {'POWER.BLUR_POWER',
               'POWER.BARRICADE_POWER','POWER.JUGGERNAUT_POWER','RELIC.STURDY_CLAMP',
               'RELIC.PARRYING_SHIELD'} or 'CARD.BODY_SLAM' in hand:
  return probabilities,False
 discard_value=bool(hand & {'CARD.REFLEX','CARD.TACTICIAN','CARD.SNEAKY_STRIKE','CARD.EVISCERATE'} or
                    effects & {'RELIC.TINGSHA','RELIC.TOUGH_BANDAGES','POWER.HOVERING_KITE_POWER'})
 hits=[]
 redundant=[]
 for i,(kind,source,*_) in enumerate(o.cand_ints):
  if kind!=2 or source<0:continue
  f=o.cand_feats[i]
  card=db.get(o.tok_ints[source,1],{})
  sig=card.get('signature',[])
  if f[6]>0 and f[10]==0 and not any('LoseHp' in x for x in sig):
   hits.append(i)
  elif f[8]>0 and f[6]==0 and not any(o.tok_feats[source,13:15]):
   if (getattr(o,'extra',None) or {}).get('coop') and card.get('target') in ('AnyAlly','AllAllies'):
    continue
   pure='cmd:CreatureCmd.GainBlock' in sig and all(x in (
    'cmd:CreatureCmd.GainBlock','hook:OnPlay','hook:OnUpgrade','cmd:CreatureCmd.TriggerAnim') for x in sig)
   if pure or (card.get('key')=='CARD.SURVIVOR' and not discard_value):
    redundant.append(i)
 if not redundant:return probabilities,False
 if not hits:
  # With utility plays still available, avoid pushing an early end turn.
  if any(k==2 and i not in redundant for i,k in enumerate(o.cand_ints[:,0])):return probabilities,False
  hits=[end]
 adjusted=probabilities.copy()
 weights=[(float(probabilities[i])+.01)*(1+min(30,float(o.cand_feats[i,6]))/15) for i in hits]
 total=sum(weights)
 freed=sum(float(probabilities[i]) for i in redundant)
 for i in redundant:adjusted[i]=0
 for i,w in zip(hits,weights):adjusted[i]+=freed*w/total
 return adjusted,True

# Each entry describes an observable trigger, not a permanent card preference.
# Conditional/delayed effects without a reliable public signal stay with the policy.
SETUPS={
 'attack':'RAGE INFLAME PROWESS FEEDING_FRENZY SETUP_STRIKE CALAMITY ONE_TWO_PUNCH MONARCHS_GAZE REAPER_FORM UNRELENTING ENVENOM ONE_FOR_ALL',
 'target':'HIGH_FIVE METEOR_SHOWER KNOW_THY_PLACE BASH BEAM_CELL BREAK COMET FALLING_STAR FEAR GAMMA_BLAST PUTREFY SHOCKWAVE SQUASH TAUNT THUNDERCLAP TREMBLE UPPERCUT ASSASSINATE DOMINATE EXPOSE',
 'guard':'FOOTWORK PROWESS ANTICIPATE ABRASIVE SHADOWMELD JUGGERNAUT BARRICADE',
 'play':'AFTERIMAGE SERPENT_FORM DANSE_MACABRE STRANGLE OBLIVION THE_SEALED_THRONE',
 'power':'STORM SUBROUTINE SIGNAL_BOOST SYNTHESIS',
 'skill':'BURST POUNCE CORRUPTION MASTER_PLANNER',
 'shiv':'ACCURACY PHANTOM_BLADES',
 'exhaust':'FEEL_NO_PAIN DARK_EMBRACE',
 'draw':'SPEEDSTER',
 'hp':'RUPTURE INFERNO',
 'soul':'HAUNT DEVOUR_LIFE',
 'doom':'SHROUD',
 'debuff':'VICIOUS SLEIGHT_OF_FLESH',
 'generate':'ARSENAL PILLAR_OF_CREATION',
 'ethereal':'SPIRIT_OF_ASH VEILPIERCER',
 'summon':'CALCIFY',
 'blade':'PARRY SWORD_SAGE CONQUEROR SEEKING_EDGE',
 'late_attack':'FINISHER BEAT_INTO_SHAPE RATTLE',
 'block_attack':'BODY_SLAM',
 'zero_attack':'FERAL',
 'exhaust_first':'EVIL_EYE',
 'shiv_area':'FAN_OF_KNIVES',
}
TRIGGERS={}
for trigger,keys in SETUPS.items():
 for key in keys.split():TRIGGERS.setdefault(key,set()).add(trigger)

# Safe, persistent payoffs with no up-front HP loss or mandatory end turn.
GROWTH={
 'DEMON_FORM':'매 턴 힘 증가','PYRE':'매 턴 에너지 증가','ETERNAL_ARMOR':'판금으로 후속 방어',
 'ECHO_FORM':'매 턴 첫 카드 재사용','DEMESNE':'매 턴 에너지와 드로우',
 'ROLLING_BOULDER':'매 턴 광역 피해 증가','CREATIVE_AI':'매 턴 파워 생성',
 'GENESIS':'매 턴 별 획득','SENTRY_MODE':'매 턴 카드 생성','SPECTRUM_SHIFT':'매 턴 무색 카드 생성',
 'UNMOVABLE':'매 턴 첫 카드 방어 2배','SERPENT_FORM':'카드마다 추가 피해',
 'SPEEDSTER':'드로우마다 광역 피해','CALAMITY':'공격마다 추가 카드',
 'REAPER_FORM':'공격 피해만큼 종말 부여','BARRICADE':'남는 방어 유지',
 'WELL_LAID_PLANS':'턴 종료 시 손패 유지',
}
GENERATORS=set('LUMINESCE WISP FUEL SUPERCRITICAL PRODUCTION ALIGNMENT ADRENALINE BIG_BANG'.split())
LIMITS={'CARD.NORMALITY','RELIC.VELVET_CHOKER','POWER.RINGING_POWER',
        'POWER.SLOTH_POWER','POWER.SMOGGY_POWER','POWER.ECHO_FORM_POWER',
        'POWER.BURST_POWER','POWER.DUPLICATION_POWER'}

def energy_plan(o,probabilities,first,name):
 """Invest a quiet turn. Only the first action must be taken before re-evaluating."""
 unchanged=probabilities,[],''
 if o.decision!=1 or o.cand_ints[first,0] not in (1,2):return unchanged
 db=catalog()
 end=next((i for i,(k,*_) in enumerate(o.cand_ints) if k==1),None)
 if end is None or o.cand_feats[end,10]!=0 or o.cand_feats[first,7]:return unchanged
 energy=int(o.tok_feats[0,6])
 hand=[]
 health=0
 for j,(kind,key,zone,*_) in enumerate(o.tok_ints):
  if kind==2 and zone==2 and o.tok_feats[j,3]:
   if o.tok_feats[j,8]>0:return unchanged
   health+=float(o.tok_feats[j,0]+o.tok_feats[j,2])
  if kind==4 and zone==3:hand.append(j)
  if (kind in (3,5) or (kind==4 and zone==3)) and db.get(key,{}).get('key') in LIMITS:return unchanged
 if not health:return unchanged
 actions={int(src):i for i,(kind,src,*_) in enumerate(o.cand_ints) if kind==2 and src>=0
          and not o.cand_feats[i,10]}
 # Preserve short fights and visible lethal attacks, even if the finisher solver abstains.
 if health<=max(16,1.5*max((float(o.cand_feats[i,6]) for i in actions.values()),default=0)):return unchanged
 available=set((getattr(o,'extra',None) or {}).get('energyOnly',[]))
 powers=[]
 fuel=[]
 for slot,j in enumerate(hand):
  f=o.tok_feats[j]
  if f[0]<0 or f[1] or f[2]>0 or f[12] or f[14]:continue
  card=db.get(o.tok_ints[j,1],{})
  key=card.get('key','').removeprefix('CARD.')
  cost=int(f[0])
  if key in GROWTH and card.get('type')=='Power':
   if j in actions and cost<=energy or (slot in available and cost>energy):
    powers.append((j,key,cost))
  if key in GENERATORS and j in actions and cost<=energy:
   base=(card.get('upgrade',{}) if f[3] else card).get('vars',{}).get('Energy',0)
   amount=base if key=='BIG_BANG' else int(f[7]) or base
   if amount>cost:fuel.append((j,amount-cost))
 options=[]
 for j,key,cost in powers:
  if j in actions:
   action=actions[j]
   reason=GROWTH[key]
   # Save retained generators when this power is already affordable.
   bonus=.53 if energy>=cost+1 or health>=40 else .39
   if key in ('PYRE','DEMON_FORM','ETERNAL_ARMOR'):bonus+=.08
  else:
   usable=[(gain,src) for src,gain in fuel if energy+gain>=cost]
   if not usable:continue
   gain,src=min(usable)
   action=actions[src]
   reason=f'에너지 {energy}→{energy+gain} · {name(j)} 가능'
   bonus=.51 if health>=40 else .35
   if key in ('PYRE','DEMON_FORM','ETERNAL_ARMOR'):bonus+=.06
  # Prefer a power that can already be played over consuming a retained card.
  if j not in actions and any(p in actions for p,_,_ in powers):continue
  options.append((bonus+.25*float(probabilities[action]),action,bonus,reason))
 if not options:return unchanged
 _,action,bonus,reason=max(options)
 if first==action:return probabilities,[action],reason
 # Interpolate with the distribution so a near-zero play can be considered,
 # without inventing policy mass for future, currently illegal actions.
 adjusted=probabilities*(1-bonus)
 adjusted[action]+=bonus
 if adjusted.argmax()!=action:return unchanged
 return adjusted,[action],reason

def body_slam_priority(o,probabilities,first):
 """Use the local player's block. An attack preview is for the current state,
 not for the state after the preceding block card."""
 db=catalog()
 slams=[i for i,(kind,src,*_) in enumerate(o.cand_ints) if kind==2 and src>=0
        and db.get(o.tok_ints[src,1],{}).get('key')=='CARD.BODY_SLAM']
 if not slams:return probabilities,[],''
 end=next((i for i,(kind,*_) in enumerate(o.cand_ints) if kind==1),None)
 if end is None:return probabilities,[],''
 block=next((float(o.tok_feats[j,2]) for j,(k,_,z,*_) in enumerate(o.tok_ints)
             if k==2 and z==1 and o.tok_feats[j,5]),0.)
 empty=[i for i in slams if not block and max(o.cand_feats[i,4],o.cand_feats[i,6],o.cand_feats[i,7])<=0]
 energy,stars=o.tok_feats[0,6:9:2]
 loss=o.cand_feats[end,10]
 effects={db.get(key,{}).get('key') for k,key,z,*_ in o.tok_ints if k in (3,5) or (k==4 and z==3)}
 pairs=[]
 if not effects & (LIMITS|{'POWER.THORNS_POWER','POWER.SHARP_HIDE_POWER'}):
  for j in slams:
   if o.cand_feats[j,7]:continue
   slam=o.tok_feats[o.cand_ints[j,1]]
   for i,(kind,src,*_) in enumerate(o.cand_ints):
    if kind!=2 or src<0 or i in slams:continue
    gain=o.cand_feats[i,8]
    if gain<=0 or o.cand_feats[i,10]>loss or o.cand_feats[i,10]>=o.hp:continue
    if i!=first and first not in slams:continue
    f=o.tok_feats[src]
    if any(x[0]<0 or x[1] or x[12] or x[14] for x in (slam,f)):continue
    if slam[0]+f[0]>energy or max(0,slam[2])+max(0,f[2])>stars:continue
    card=db.get(o.tok_ints[src,1],{})
    if card.get('target')=='AnyAlly' or 'HpLoss' in card.get('vars',{}):continue
    if o.cand_feats[i,7] and o.cand_ints[i,2]==o.cand_ints[j,2]:continue
    # Favor actual block and survival over the policy's standalone defense score.
    score=gain+loss-o.cand_feats[i,10]+o.cand_feats[i,6]-f[0]
    pairs.append((score,probabilities[i],probabilities[j],i,j))
 adjusted=probabilities.copy()
 if pairs and not o.cand_feats[first,7]:
  _,_,_,i,j=max(pairs)
  if first in slams:
   # Several targets/copies can all represent the same premature attack.
   share=sum(float(adjusted[k]) for k in slams)
   adjusted[slams]=0
   adjusted[i]+=share
  elif empty:
   adjusted[i]+=adjusted[empty].sum()
   adjusted[empty]=0
  return adjusted,[i,j],f'방어 {block:g}→{block+o.cand_feats[i,8]:g} 예상'
 if not empty:return probabilities,[],''
 # No affordable setup. Never spend an otherwise empty attack, even at cost 0.
 mass=adjusted[empty].sum()
 adjusted[empty]=0
 alternatives=[i for i,(kind,*_) in enumerate(o.cand_ints) if kind==2 and i not in empty
               and o.cand_feats[i,10]<=loss and (o.cand_feats[i,6]>0 or o.cand_feats[i,10]<loss)]
 best=max(alternatives,key=lambda i:(loss-o.cand_feats[i,10]+o.cand_feats[i,6],adjusted[i]),default=end)
 if first in empty:
  if not alternatives:
   best=max((i for i,(kind,*_) in enumerate(o.cand_ints) if kind in (1,2) and i not in empty),
            key=lambda i:adjusted[i],default=end)
  adjusted[best]+=mass
 else:adjusted[first]+=mass
 return adjusted,[],''

def combo_priority(o,probabilities,first):
 """Search the visible hand for legal trigger pairs, then reweight the opener."""
 unchanged=probabilities,[],''
 if o.decision!=1:return unchanged
 adjusted,order,reason=body_slam_priority(o,probabilities,first)
 if order:return adjusted,order,reason
 if adjusted is not probabilities:
  probabilities=adjusted
  first=int(adjusted.argmax())
  unchanged=probabilities,[],''
 if o.cand_ints[first,0]!=2:return unchanged
 db=catalog()
 cards={}
 for i,(kind,src,*_) in enumerate(o.cand_ints):
  if kind!=2 or src<0 or o.tok_ints[src,2]!=3:continue
  f=o.tok_feats[src]
  # Reserve fixed stars separately. X costs remain outside the pair search.
  if f[0]<0 or f[1] or f[2]>o.tok_feats[0,8] or f[12] or f[14]:continue
  card=db.get(o.tok_ints[src,1])
  if card and card['key']!='CARD.BODY_SLAM':cards[i]=(int(src),int(f[0]),card)
 if first not in cards or len(cards)<2:return unchanged
 if o.cand_feats[first,7]>0 or o.cand_feats[first,10]>=o.hp:return unchanged
 active={db.get(key,{}).get('key') for kind,key,zone,*_ in o.tok_ints
         if kind in (3,5) or (kind==4 and zone==3)}
 if active & LIMITS:return unchanged
 enemies=sum(1 for t,(k,_,z,*_) in enumerate(o.tok_ints) if k==2 and z==2 and o.tok_feats[t,3])
 drawable='POWER.NO_DRAW_POWER' not in active and any(k==4 and z in (4,5,16,17,18) for k,_,z,*_ in o.tok_ints)
 end=next((i for i,k in enumerate(o.cand_ints[:,0]) if k==1),None)
 if end is None:return unchanged
 loss=float(o.cand_feats[end,10])
 energy=int(o.tok_feats[0,6])
 def stars(src):return max(0,int(o.tok_feats[src,2]))
 def benefit(i,j):
  source,price,setup=cards[i]
  src,cost,follow=cards[j]
  preview=o.cand_feats[j]
  left=energy-price-cost
  if stars(source)+stars(src)>o.tok_feats[0,8]:return
  if source==src or left<0 or max(o.cand_feats[i,10],preview[10])>=o.hp:return
  if o.cand_feats[i,10]>loss or (price and preview[10]>0 and left<1):return
  if follow['key']=='CARD.FTL':return
  if 'HpLoss' in setup.get('vars',{}) and setup['key']!='CARD.HAUNT':return
  attack=follow.get('type')=='Attack' and preview[6]>0
  guard=preview[8]>0 and 'Block' in follow.get('vars',{})
  if attack and active & {'POWER.THORNS_POWER','POWER.SHARP_HIDE_POWER'}:return
  key=setup['key'][5:]
  nxt=follow['key'][5:]
  family=TRIGGERS.get(key,())
  if o.cand_feats[i,7]>0:return
  own_target=int(o.cand_ints[i,2])
  target=int(o.cand_ints[j,2])
  sig=follow.get('signature',[])
  values=follow.get('vars',{})
  skill=follow.get('type')=='Skill'
  power=follow.get('type')=='Power'
  can_block=loss>0 or bool(active & {'POWER.BARRICADE_POWER','POWER.JUGGERNAUT_POWER','CARD.BODY_SLAM'})
  if nxt=='FINISHER' and setup['type']=='Attack' and key!='FINISHER':return '공격 후 마무리 1회 추가'
  if nxt=='BEAT_INTO_SHAPE' and setup['type']=='Attack' and own_target==target and target>=0:return '같은 적 공격 후 단조 증가'
  if nxt=='RATTLE' and 'OstyDamage' in setup['vars']:return '골골이 공격 후 반복 증가'
  if nxt=='EVIL_EYE' and o.tok_feats[source,11] and can_block:return '소멸 후 추가 방어'
  if nxt=='SOVEREIGN_BLADE' and 'blade' in family:
   if key=='PARRY' and can_block:return '검 사용 시 방어 획득'
   if key=='SWORD_SAGE':return '군주의 칼날 재사용'
   if key=='CONQUEROR' and own_target==target and target>=0:return '같은 적에게 검 피해 2배'
   if key=='SEEKING_EDGE' and enemies>1:return '군주의 칼날 광역 공격'
  if key=='AFTERIMAGE' and can_block:
   amount=int(o.tok_feats[source,7]) or 1
   return f'추가 방어 {amount} 예상'
  if key=='SERPENT_FORM':return '사용 시 추가 피해'
  if key=='DANSE_MACABRE' and cost>=setup['vars']['Energy'] and can_block:return '비용 조건으로 방어 획득'
  if key=='THE_SEALED_THRONE':return '카드 사용 시 별 획득'
  if key in ('STRANGLE','OBLIVION') and 'POWER.ARTIFACT_POWER' not in active:
   return '사용 시 '+('적 체력 감소' if key=='STRANGLE' else '종말 부여')
  if guard:
   if key in ('FOOTWORK','PROWESS','ABRASIVE','ANTICIPATE') and can_block:return '민첩으로 방어 증가'
   if key=='SHADOWMELD' and can_block:return '방어 획득량 2배'
   if key=='JUGGERNAUT':return '방어 획득 시 추가 피해'
   if key=='BARRICADE' and preview[8]>loss:return '남는 방어 유지'
  if attack:
   if key=='RAGE' and can_block:
    amount=int(o.tok_feats[source,7]) or (5 if o.tok_feats[source,3] else 3)
    return f'공격마다 방어 {amount}'
   if key in ('INFLAME','PROWESS','SETUP_STRIKE','FEEDING_FRENZY'):return '힘으로 공격 피해 증가'
   if key=='CALAMITY':return '공격 카드 추가 생성'
   if key=='ONE_TWO_PUNCH':return '다음 공격 재사용'
   if key=='ONE_FOR_ALL' and cost==0:return '0비용 공격 강화'
   if key=='UNRELENTING' and cost>0:return '다음 공격 비용 0'
   if key=='MONARCHS_GAZE' and loss and 'POWER.ARTIFACT_POWER' not in active:return '공격 시 적 힘 감소'
   if key=='FERAL' and cost==0:return '0비용 공격 회수'
   if key=='FAN_OF_KNIVES' and nxt=='SHIV' and enemies>1:return '단도 광역 공격'
   if 'shiv' in family and nxt=='SHIV':return '단도 피해 증가'
   if key=='CALCIFY' and 'OstyDamage' in values:return '골골이 피해 증가'
   if target>=0 and preview[6]>o.tok_feats[target,2] and 'POWER.ARTIFACT_POWER' not in active:
    if key=='ENVENOM':return '공격으로 중독 부여'
    if key=='REAPER_FORM':return '피해만큼 종말 부여'
   if 'target' in family and (own_target==target and target>=0 or setup.get('target')=='AllEnemies'):
    if key=='EXPOSE':
     if target>=0 and o.tok_feats[target,2]>0:return '먼저 적 방어 제거'
    elif key!='EXPOSE' and not active & {'POWER.ARTIFACT_POWER','POWER.VULNERABLE_POWER'}:
     return '취약 후 공격 피해 증가'
  if 'power' in family and power:
   if key=='SYNTHESIS' and cost>0:return '다음 파워 비용 0'
   if key=='SIGNAL_BOOST':return '다음 파워 재사용'
   if key=='STORM':return '파워 사용 시 전기 영창'
   if key=='SUBROUTINE':return '파워 사용 시 에너지 획득'
  if skill:
   if key=='BURST' and nxt not in ('BURST','BATTLE_TRANCE') and 'HpLoss' not in values:return '다음 스킬 재사용'
   if key=='POUNCE' and cost>0:return '다음 스킬 비용 0'
   if key=='CORRUPTION' and cost>0:return '스킬 비용 0 · 사용 후 소멸'
   if key=='MASTER_PLANNER':return '스킬에 교활 부여'
  if 'exhaust' in family and o.tok_feats[src,11]:
   if key=='FEEL_NO_PAIN' and can_block:return '소멸 시 방어 획득'
   if key=='DARK_EMBRACE' and drawable:return '소멸 시 카드 뽑기'
  if key=='SPEEDSTER' and nxt in DRAWS and drawable:return '드로우마다 광역 피해'
  if 'soul' in family and nxt=='SOUL':return '영혼으로 '+('소환' if key=='DEVOUR_LIFE' else '적 체력 감소')
  if 'hp' in family and nxt in ('BLOODLETTING','OFFERING','HEMOKINESIS') and o.hp>loss+values.get('HpLoss',0)+6:
   return '체력 소모 시 '+('힘 획득' if key=='RUPTURE' else '광역 피해')
  if 'POWER.ARTIFACT_POWER' not in active:
   if key=='SHROUD' and 'DoomPower' in values and can_block:return '종말 부여 시 방어 획득'
   if key=='VICIOUS' and ('VulnerablePower' in values or nxt in ('SHOCKWAVE','UPPERCUT','PUTREFY')) and drawable:return '취약 부여 시 카드 뽑기'
   if key=='SLEIGHT_OF_FLESH' and values.keys() & {'VulnerablePower','WeakPower','DoomPower','PoisonPower'}:return '약화 효과로 추가 피해'
  if 'generate' in family and 'ref:CARD.SHIV' in sig and nxt in ('BLADE_DANCE','CLOAK_AND_DAGGER'):
   if key=='ARSENAL':return '단도 생성 시 힘 획득'
   if can_block:return '단도 생성 시 방어 획득'
  if o.tok_feats[src,9]:
   if key=='SPIRIT_OF_ASH' and can_block:return '휘발성 사용 시 방어 획득'
   if key=='VEILPIERCER' and cost>0:return '휘발성 비용 0'
 # Evaluate every legal pair. The best follow-up may not be the current
 # policy winner. Price, exposed HP, and actual trigger count limit the bonus.
 options=[]
 for i,(source,price,setup) in cards.items():
  matches={j:r for j in cards if (r:=benefit(i,j))}
  for j,reason in matches.items():
   src,cost,follow=cards[j]
   left=energy-price-cost
   if i!=first and j!=first:
    if o.cand_feats[j,10]>o.cand_feats[first,10] and loss and setup['key']!='CARD.RAGE':continue
    if o.cand_feats[first,6]>0 and o.cand_feats[j,6]==0 and loss==0:continue
   if setup['key']=='CARD.RAGE' and loss and o.cand_feats[j,10]>o.cand_feats[first,10]:
    if left<1 and o.cand_feats[j,10]-max(3,o.tok_feats[source,7])>o.cand_feats[first,10]:continue
   costs={cards[k][0]:(cards[k][1],stars(cards[k][0])) for k in matches if cards[k][0]!=src}
   spare=left
   spare_stars=o.tok_feats[0,8]-stars(src)-stars(source)
   extra=0
   for c,star in sorted(costs.values()):
    if c>spare:break
    if star>spare_stars:continue
    spare-=c
    spare_stars-=star
    extra+=1
   p=float(probabilities[i])
   if i!=first and price and p<(.01 if extra or left>=2 else .05) and j!=first:continue
   share=.52+.04*min(3,extra)+.02*min(2,left)
   if setup['key']=='CARD.RAGE':
    share+=.06
    reason+=f' · 최대 {extra+1}회' if extra else ''
   saved=max(0.,loss-float(o.cand_feats[j,10]))
   rank=p+.65*float(probabilities[j])+.15*saved/max(1.,loss)+.04*min(extra,3)
   if first in (i,j):rank+=.32
   options.append((rank,i,j,share,reason))
 if not options:return unchanged
 _,i,j,share,reason=max(options,key=lambda opt:opt[0])
 matched_policy=first==j
 # When an attack also draws, use it after Rage and before a plain strike.
 # The two attacks must fit together. Re-evaluate after each observed play.
 if cards[i][2]['key']=='CARD.RAGE' and cards[j][2]['key'].startswith('CARD.STRIKE_') and drawable:
  draw_attacks=[k for k,(src,cost,card) in cards.items()
                if card['key'][5:] in DRAWS and card['type']=='Attack' and benefit(i,k)
                and o.cand_ints[k,2]==o.cand_ints[j,2] and o.cand_feats[k,10]<=o.cand_feats[j,10]
                and cards[i][1]+cards[j][1]+cost<=energy and stars(src)==0]
  if draw_attacks:j=max(draw_attacks,key=lambda k:probabilities[k])
 if first==i:return probabilities,[int(i),int(j)],reason
 if not matched_policy:
  # Never trade away the policy's immediate defense for a setup with no cover.
  if loss and o.cand_feats[first,10]<loss and o.cand_feats[j,10]>o.cand_feats[first,10]:return unchanged
  if cards[first][2]['key'][5:] in DRAWS and drawable:
   if (not benefit(i,first) and cards[first][1]+cards[i][1]+cards[j][1]<=energy
       and sum(stars(cards[k][0]) for k in (first,i,j))<=o.tok_feats[0,8]):
    return probabilities,[int(first)],'연계 비용 확보 · 뽑은 뒤 재평가'
  share*=.83
 if probabilities[i]+share*probabilities[first]<=max((p for k,p in enumerate(probabilities) if k not in (first,i)),default=0):return unchanged
 adjusted=probabilities.copy()
 moved=share*float(probabilities[first])
 adjusted[first]-=moved
 adjusted[i]+=moved
 if adjusted.argmax()!=i:return unchanged
 return adjusted,[int(i),int(j)],reason

# Unconditional draws only. Exclude forced hand replacement and card selection.
DRAWS=set('BACKFLIP SHRUG_IT_OFF ADRENALINE BIG_BANG GLOW MINION_STRIKE DAGGER_THROW SKIM FINESSE FLASH_OF_STEEL COOLHEADED MASTER_OF_STRATEGY POMMEL_STRIKE SWEEPING_BEAM BATTLE_TRANCE ESCAPE_PLAN EXPERTISE SOUL SPOILS_OF_BATTLE SCOURGE HUDDLE_UP PARSE DRUM_OF_BATTLE SCRAWL ACROBATICS PREPARED'.split())

def draw_priority(o,probabilities,order,reason):
 """Reserve the visible line but commit only the draw. New hand = new plan."""
 unchanged=probabilities,order,reason
 if not order or o.decision!=1:return unchanged
 db=catalog()
 line=[int(o.cand_ints[i,1]) for i in order]
 first=db[o.tok_ints[line[0],1]]['key'][5:]
 if first in GENERATORS or first in DRAWS or first in ('AFTERIMAGE','SERPENT_FORM','STRANGLE','OBLIVION',
    'SPEEDSTER','THE_SEALED_THRONE','BURST','POUNCE','CORRUPTION','MASTER_PLANNER','DANSE_MACABRE'):return unchanged
 hand=sum(1 for k,_,zone,*_ in o.tok_ints if k==4 and zone==3)
 # Draw pile, discard pile and publicly known top cards. Do not inspect identities.
 stock=sum(1 for k,_,zone,*_ in o.tok_ints if k==4 and zone in (4,5,16,17,18))
 if not stock:return unchanged
 effects={db.get(key,{}).get('key') for kind,key,zone,*_ in o.tok_ints if kind in (3,5)}
 if effects & (LIMITS|{'POWER.NO_DRAW_POWER','POWER.CONFUSED_POWER','POWER.CONFUSION_POWER','RELIC.SNECKO_EYE'}):return unchanged
 end=next((i for i,(kind,*_) in enumerate(o.cand_ints) if kind==1),None)
 if end is None:return unchanged
 loss=o.cand_feats[end,10]
 if loss>=o.hp:return unchanged
 reserve=sum(int(o.tok_feats[j,0]) for j in line)
 energy=int(o.tok_feats[0,6])
 options=[]
 for i,(kind,src,*_) in enumerate(o.cand_ints):
  if kind!=2 or src<0 or src in line:continue
  f=o.tok_feats[src]
  if f[0]<0 or f[1] or f[2]>0 or f[14] or o.cand_feats[i,10]>loss:continue
  card=db.get(o.tok_ints[src,1],{})
  key=card.get('key','')[5:]
  if key not in DRAWS or card['type']=='Power':continue
  # Don't lose an existing trigger, e.g. Rage before a draw attack.
  if card['type']=='Attack' and (loss or first in TRIGGERS or effects & {'POWER.THORNS_POWER','POWER.SHARP_HIDE_POWER'}):continue
  if o.cand_feats[i,8] and ('guard' in TRIGGERS.get(first,()) or first=='BARRICADE'):continue
  if f[11] and first in ('DARK_EMBRACE','FEEL_NO_PAIN'):continue
  if key=='SOUL' and first in ('HAUNT','DEVOUR_LIFE'):continue
  if key=='BATTLE_TRANCE' and any(db[o.tok_ints[j,1]]['key'][5:] in DRAWS for j in line):continue
  if loss and f[0]>0 and o.cand_feats[i,10]>=loss:continue
  values=(card.get('upgrade',{}) if f[3] else {}).get('vars',{})
  def value(k,n):return int(values.get(k,card.get('vars',{}).get(k,n)))
  gain=value('Energy',0) if key in GENERATORS else 0
  left=energy-int(f[0])+gain-reserve
  if left<0:continue
  n=min(stock,11-hand,value('Cards',10 if key=='SCRAWL' else 1))
  if n<1 or (key in ('ACROBATICS','PREPARED') and n<2):continue
  bonus=.35+.06*min(3,n)+.035*min(2,left)+(.06 if f[0]<=gain else 0)
  if key=='BATTLE_TRANCE':bonus-=.05
  if left==0 and f[0]>gain and o.cand_feats[i,10]>=loss:bonus-=.06
  options.append((float(probabilities[i])+bonus,i,bonus,n,left))
 if not options:return unchanged
 _,i,bonus,n,left=max(options)
 adjusted=probabilities*(1-bonus)
 adjusted[i]+=bonus
 if adjusted.argmax()!=i:return unchanged
 return adjusted,[int(i)],f'{n}장 뽑기 · 연계 {reserve} 확보 · 여유 {left}'

def branch_labels(count):
 branches={1:['현재 경로'],2:['왼쪽','오른쪽'],3:['왼쪽','가운데','오른쪽']}
 return branches.get(count,[f'왼쪽에서 {n+1}번째' for n in range(count)])

def map_branches(o):
 moves=[i for i,(kind,*_) in enumerate(o.cand_ints) if kind==15]
 if not moves:return {}
 def column(i):
  source=int(o.cand_ints[i,1])
  return o.tok_feats[source,1] if source>=0 else i
 moves.sort(key=column)
 return dict(zip(moves,branch_labels(len(moves))))

def route_advice(o,probabilities,branches,room_key,room_name):
 """Compare legal moves. If forced, preview the first downstream fork separately."""
 nodes={(int(f[0]),int(f[1])):j for j,((kind,*_),f) in enumerate(zip(o.tok_ints,o.tok_feats)) if kind==8}
 current=next((j for j in nodes.values() if o.tok_feats[j,4]),None)
 preview=(getattr(o,'extra',None) or {}).get('mapPreview',False)
 def directions(origin,points):
  if origin is None:return branch_labels(len(points))
  column=o.tok_feats[origin,1]
  labels=[]
  for j in points:
   delta=o.tok_feats[j,1]-column
   labels.append('왼쪽 위' if delta<0 else '오른쪽 위' if delta>0 else '바로 위')
  # Multiple available rooms can lie on the same side, e.g. with a travel relic.
  if len(set(labels))!=len(labels):return branch_labels(len(points))
  return labels
 def children(j):
  f=o.tok_feats[j]
  return [nodes[pos] for col in f[6:9] if col>0 and (pos:=(int(f[0])+1,int(col)-1)) in nodes]
 moves=list(branches)
 destinations=[int(o.cand_ints[i,1]) for i in moves]
 if any(j not in nodes.values() for j in destinations):return None
 first_step=directions(current,destinations)[0]+' · '+room_name(destinations[0])
 action='이동 가능해지면' if preview else '지금 이동'
 forced=[]
 while len(destinations)==1:
  j=destinations[0]
  forced.append(j)
  destinations=children(j)
 if not destinations:
  return moves[0],[action+' · '+first_step],[
   (first_step,None,' → '.join(map(room_name,forced[1:5])))]

 def advance(key,hp,gold):
  if key=='Shop':gold=max(0,gold-150)
  if key=='RestSite' and hp<.65:hp=min(1.,hp+.3)
  if key in ('Elite','Monster'):
   hp=max(0.,hp-(.2 if key=='Elite' else .08))
   gold+=25 if key=='Elite' else 15
  return hp,gold

 @lru_cache(None)
 def best(j,depth,hp,gold):
  key=room_key(j)
  # Relative room values, not win probabilities. Temper repeated shops and
  # risky fights by updating the estimated resources along each path.
  shop=min(3.0,gold/60)-1.2
  fight=.65 if hp>=.45 else -1.25
  score={'Monster':fight,'Elite':2.1 if hp>=.68 else (.1 if hp>=.45 else -3.5),
         'RestSite':2.6 if hp<.55 else 1.2,'Treasure':2.2,'Shop':shop,'Unknown':.75}.get(key,0.)
  if key=='Unknown' and not forced and depth==0:
   mob,chest,store=map(float,o.tok_feats[j,16:19])
   if min(mob,chest,store)>=0 and mob+chest+store<=1.001:
    score+=mob*(fight-.75)+chest*(2.2-.75)+store*(shop-.75)
  hp,gold=advance(key,hp,gold)
  links=children(j)
  if depth>=4 or not links:return score,[j]
  future,path=max((best(child,depth+1,hp,gold) for child in links),key=lambda x:x[0])
  return score+.78*future+.12*(len(links)-1),[j]+path

 options=[]
 hp,gold=o.hp/max(o.max_hp,1),o.gold
 for j in forced:hp,gold=advance(room_key(j),hp,gold)
 labels=directions(forced[-1] if forced else current,destinations)
 for n,(label,j) in enumerate(zip(labels,destinations)):
  score,path=best(j,0,hp,gold)
  if not forced:
   score+=.65*math.log(.08+float(probabilities[moves[n]]))
  options.append((score,n,label+' · '+room_name(j),path))
 options.sort(key=lambda x:-x[0])
 weights=[math.exp((score-options[0][0])/1.8) for score,*_ in options]
 total=sum(weights)
 rows=[]
 for (score,n,name,path),w in zip(options,weights):
  hint=f'{score:+.1f}점'
  if len(path)>1:hint+='  ·  이후 '+' → '.join(map(room_name,path[1:]))
  rows.append((name,w/total,hint))
 if forced:
  tips=[action+' · '+first_step,f'{len(forced)}칸 이동 후 분기 예상 · '+rows[0][0]]
  return moves[0],tips,rows
 chosen=moves[options[0][1]]
 tips=[('이동 가능해지면 · ' if preview else '추천 경로 · ')+rows[0][0]]
 if len(destinations)==2:
  left,right=map(children,destinations)
  if len(left)==1 and left==right:
   tips.append(f'두 길 모두 다음은 {room_name(left[0])} · 현재 HP {o.hp}/{o.max_hp}')
 return chosen,tips,rows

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
