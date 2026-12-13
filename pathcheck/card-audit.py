"""Inventory the installed policy catalog and exercise representative ordered pairs."""
import sys,csv
from pathlib import Path
from types import SimpleNamespace
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import strategy as s,overlay
cards={e['key'][5:]:e for e in s.catalog().values() if e['key'].startswith('CARD.')}
labels=dict(attack='공격 전',target='대상 방어·취약',guard='방어 전',play='카드 사용 전',power='파워 전',
 skill='스킬 전',shiv='단도 전',exhaust='소멸 전',draw='드로우 전',hp='체력 소모 전',soul='영혼 전',
 doom='종말 전',debuff='해로운 효과 전',generate='단도 생성 전',ethereal='휘발성 전',summon='골골이 공격 전',
 blade='군주의 칼날 전',late_attack='공격 후',block_attack='방어 후',zero_attack='0비용 공격 전',
 exhaust_first='소멸 후',shiv_area='여러 적에게 단도 사용 전')
def rules(k):
 tags=[labels[t] for t in sorted(s.TRIGGERS.get(k,()))]
 if k in s.GROWTH:tags.append('안전한 턴 · '+s.GROWTH[k])
 if k in s.DRAWS:tags.append('연계 비용 확보 후 드로우')
 if k in s.GENERATORS:tags.append('에너지 확보')
 return ' / '.join(tags)

def check_pair(a,b,loss):
 o=SimpleNamespace(decision=1,hp=70,tok_ints=np.zeros((8,5),dtype=int),tok_feats=np.zeros((8,20)),
   cand_ints=np.array([[2,1,-1],[2,2,-1],[1,-1,-1]]),cand_feats=np.zeros((3,11)))
 o.tok_feats[0,6]=8
 o.tok_feats[0,8]=10
 o.cand_feats[:,10]=loss
 o.tok_ints[3:5,:3]=[2,0,2]
 o.tok_feats[3:5,0]=80
 o.tok_feats[3:5,3:5]=1
 o.tok_feats[3,2]=1
 o.tok_feats[3,8]=loss
 o.tok_ints[5:,:3]=[4,cards['SHIV']['id'],4]
 for i,k in enumerate((a,b)):
  e=cards[k];v=e['vars']
  j=i+1
  o.tok_ints[j,:3]=[4,e['id'],3]
  o.tok_feats[j,[0,1,2,9,11,12]]=[e['cost'],e['cost_x'],e['star_cost'],'Ethereal' in e['keywords'],'Exhaust' in e['keywords'],'Unplayable' in e['keywords']]
  if e['target']=='AnyEnemy':o.cand_ints[i,2]=3
  o.cand_feats[i,6]=v.get('Damage',v.get('OstyDamage',0))
  o.cand_feats[i,8]=v.get('Block',0)
  o.cand_feats[i,10]=max(0,loss-o.cand_feats[i,8])
 p=np.array([.86,.13,.01])
 q,line,why=s.combo_priority(o,p,0)
 hit=line==[1,0]
 if not line:q,line,why=s.energy_plan(o,p,0,lambda j:'power')
 if line:q,line,why=s.draw_priority(o,q,line,why)
 assert abs(sum(q)-1)<1e-6 and min(q)>=0 and all(np.isfinite(q)),(a,b,q)
 if line:assert line[0]==q.argmax() and len(set(line))==len(line),(a,b,line,q)
 return hit

if __name__=='__main__':
 assert not (set(s.TRIGGERS)|s.DRAWS|s.GENERATORS|set(s.GROWTH))-cards.keys()
 probes='STRIKE_IRONCLAD DEFEND_IRONCLAD SHRUG_IT_OFF BACKFLIP SHIV SKIM DEMON_FORM SOUL BLOODLETTING SOVEREIGN_BLADE SIC_EM BASH SCOURGE BLADE_DANCE'.split()
 probes+=[next(k for k,v in cards.items() if 'Ethereal' in v['keywords'] and v['cost']>=0 and v['star_cost']<1)]
 hits=set()
 count=0
 for k,e in cards.items():
  for other in probes:
   for loss in (0,6):
    if check_pair(other,k,loss):hits.add(k)
    if check_pair(k,other,loss):hits.add(k)
    count+=2
 print(len(cards),'cards;',count,'synthetic pair cases;',len(s.TRIGGERS),'order rules;',len(s.GROWTH),'growth;',len(s.DRAWS),'draw;',len(s.GENERATORS),'energy; unmatched',sorted(set(s.TRIGGERS)-hits))
 assert not set(s.TRIGGERS)-hits
 with (root/'guides/card-priority.csv').open('w',encoding='utf-8-sig',newline='') as f:
  out=csv.writer(f,lineterminator='\n')
  out.writerow(['카드 ID','카드명','종류','기본 에너지','기본 별','개별 순서 보정 조건'])
  for k,e in sorted(cards.items()):
   out.writerow([k,overlay.LOC.get(k,k),e['type'],'X' if e['cost_x'] else e['cost'] if e['cost']>=0 else '—',max(0,e['star_cost']),rules(k) or '기본 정책 및 공통 규칙'])
