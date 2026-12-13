"""Floating read-only HUD. Only public, version-bound frames enter the policy."""
import core as C
import strategy,panel
from core import Path,os,sys,time
import re,threading,queue,ctypes
LIVE=Path(os.environ['LOCALAPPDATA'])/'SpireLab'
VOC=(C.OLD/'engine/catalog/vocab.txt').read_text('utf8').splitlines()
LOC={}
for file in ('cards','relics','potions','monsters','events','ancients','rest_site','rewards'):
 for key,value in C.read('runtime/res/localization/kor/'+file+'.json',{}).items():
  if key.endswith(('.title','.name')):LOC[key.rsplit('.',1)[0]]=re.sub(r'\[.*?\]','',value)
LOC.update(SKIP='건너뛰기',SKIP_CARD='건너뛰기',REROLL='다시 뽑기',SMITH='강화',HEAL='휴식',REST='휴식',CARD_REMOVAL='카드 제거',Monster='일반 전투',Elite='엘리트',Unknown='미지',Treasure='보물',RestSite='휴식처',Shop='상점',Boss='보스',Ancient='고대의 존재',CardReward='카드 보상',GoldReward='골드',PotionReward='포션',RelicReward='유물')
kinds='대기 전투 카드선택 카드보상 묶음 보상 이벤트 휴식처 상점 보물 미니게임 지도 종료'.split()
def visible(text):
 # Never guess an unresolved localization variable (including nested choices).
 if not text or '{' in text or '}' in text:return ''
 return ' '.join(re.sub(r'\[/?[a-zA-Z][^]]*\]','',text).split())

def event_option(o,i):
 info=(o.extra or {}).get('events',{}).get(str(i),{})
 pos=info.get('button')
 button=f'화면 {pos}번' if pos else f'후보 {i+1}'
 key=o.labels[i] if o.labels else ''
 title=visible(info.get('title')) or visible(LOC.get(key)) or visible(LOC.get(key.split('.')[-1]))
 effect=visible(info.get('description'))
 if key=='THE_FUTURE_OF_POTIONS.pages.INITIAL.options.POTION':
  deal=re.fullmatch(r'(.+?)(?:을\(를\)|을|를) 잃습니다\. 강화된 (.+?) 카드를 얻습니다\.?',effect)
  if deal:
   potion,reward=deal.groups()
   return button+' · '+potion+' 교환','강화된 '+reward+' 카드 3장 중 1장 선택'
  en=re.fullmatch(r'Lose (.+?)\. Obtain an Upgraded (Common|Uncommon|Rare) (Attack|Skill|Power)\.',effect)
  if en:
   potion,rarity,kind=en.groups()
   potion=LOC.get(info.get('potion'),potion)
   reward={'Common':'일반','Uncommon':'고급','Rare':'희귀'}[rarity]+' '+{'Attack':'공격','Skill':'스킬','Power':'파워'}[kind]
   return button+' · '+potion+' 교환','강화된 '+reward+' 카드 3장 중 1장 선택'
 return button+' · '+(title or '이벤트 선택지'),effect or '게임 화면에서 비용과 효과 확인'

def event_tips(o,first):
 name,effect=event_option(o,first)
 if not name.startswith('화면'):return []
 if name.endswith(' 교환') and effect.startswith('강화된 '):
  goal=effect.split(' 카드')[0]
  retained=[]
  for i,(kind,*_) in enumerate(o.cand_ints):
   if i==first or kind!=12:continue
   other=event_option(o,i)[0]
   if other.endswith(' 교환'):retained.append(other.split(' · ')[1][:-3])
  keep='유지 · '+' / '.join(retained)
  if {'화염 포션','폭발성 앰플'}<=set(retained):keep='화염과 폭발성 앰플을 남겨 즉시 피해 확보'
  elif {'취약 포션','화염 포션'}<=set(retained):keep='취약과 화염 포션을 남겨 단일 적에 대비'
  elif {'취약 포션','폭발성 앰플'}<=set(retained):keep='취약과 폭발성 앰플을 남겨 다수전에 대비'
  return [name.split(' · ')[0]+' 추천 · '+goal+' 확보 기회']+([keep] if retained else [])
 return [name.split(' · ')[0]+' 추천 · 아래에서 효과 확인']

def token_name(o,j):
 if j<0:return ''
 name=VOC[o.tok_ints[j,1]]
 entry=name.split(':')[-1] if ':' in name else name.partition('.')[2]
 return (visible(LOC.get(entry,entry)) or '대상')+('+' if o.tok_ints[j,0]==4 and o.tok_feats[j,3]>0 else '')
def party_target(o,i):
 coop=(o.extra or {}).get('coop',{})
 seat=coop.get('targets',{}).get(str(i))
 if not seat:return ''
 if seat==coop['seat']:return '나'
 target=int(o.cand_ints[i,2])
 key=VOC[o.tok_ints[target,1]].split('.')[-1]
 char=C.NAMES.get(key,token_name(o,target)).rstrip(' *')
 return f'{seat}P {char}'

def desc(o,i):
 kind,a,b,key,_=map(int,o.cand_ints[i]);f=o.cand_feats[i]
 def tok(j):return token_name(o,j)
 src=tok(a) or LOC.get(VOC[key].split(':')[-1],'')
 raw=o.labels[i] if o.labels else ''
 if kind==18:return f"도구 {'대' if f[2] else '소'} · ({int(f[0])},{int(f[1])})"
 if kind==9:return f'카드 묶음 {int(f[0])+1}'
 if kind==15:
  return strategy.map_branches(o)[i]+'  ·  '+(src or '이동')
 if kind==12:return event_option(o,i)[0]
 if kind==10 and a>=0 and o.tok_ints[a,0]==6:return '포션 받기 · '+tok(a)
 if kind==10 and raw in LOC:src=LOC[raw]
 if kind==13:src=LOC.get(raw,src)
 if kind==8:src=LOC.get(raw,src)
 if kind==11:
  if o.decision==5:
   pending=10 in o.cand_ints[:,0] or any(k==6 and zone==8 for k,_,zone,*_ in o.tok_ints)
   return '남은 보상 건너뛰기' if pending else '보상 수령 완료 · 지도 열기'
  return {7:'휴식처 나가기',8:'상점 나가기'}.get(o.decision,'현재 화면 닫기')
 if kind in (1,6,17):return {1:'턴 종료',6:'선택 확정',17:'유물 건너뛰기'}[kind]
 src=visible(src) or visible(raw) or f'선택지 {i+1}'
 if kind in (2,3) and b>=0:
  seat=party_target(o,i)
  if seat or kind!=3 or o.tok_ints[b,2]!=1:
   src+='  →  '+(seat or tok(b))+' ('+str(int(o.tok_feats[b,0]))+' HP)'
 return {3:'포션 사용 · ',4:'포션 버리기 · ',14:'구입 · '}.get(kind,'')+src+(f'  {f[0]:g} G' if kind==14 else '')
STAT_INK={'피해':'#efbd88','방어':'#8cccf2','손실':'#f39d9d'}
PROBABILITY_INK='#c3b9ef'
def hint_spans(hint):
 """Share the combat number accents between Godot and the optional desktop viewer."""
 spans=[]
 start=0
 for match in re.finditer(r'(피해|방어|손실) ([-+\d.eE]+)',hint):
  label,amount=match.groups()
  if amount=='0':continue
  spans.append(dict(text=hint[start:match.start(2)],color='#b1c4d5'))
  spans.append(dict(text=amount,color=STAT_INK[label]))
  start=match.end()
 if spans and start<len(hint):spans.append(dict(text=hint[start:],color='#b1c4d5'))
 return spans

def percent(prob):
 return '—' if prob is None else f'{prob:.1%}'

def analyze(m,frame,feedback=None):
 o=C.parse(frame)
 coop=(o.extra or {}).get('coop')
 party=f"{coop['seat']}P/{coop['size']}인" if coop else ''
 t=time.perf_counter()
 ids,p,v=C.infer(m,[o])
 elapsed=(time.perf_counter()-t)*1000
 probabilities=p[0,:o.num_actions]
 finish=strategy.finishing_line(o,probabilities)
 adjusted=False
 if not finish:probabilities,adjusted=strategy.guard_priority(o,probabilities)
 first=finish[0] if finish else (int(probabilities.argmax()) if adjusted else ids[0])
 combo=[]
 reserved=[]
 if not finish:
  probabilities,combo,reason=strategy.combo_priority(o,probabilities,first)
  if not combo:
   first=int(probabilities.argmax())
   probabilities,combo,reason=strategy.energy_plan(o,probabilities,first,lambda j:token_name(o,j))
  if combo:
   planned=combo
   probabilities,combo,reason=strategy.draw_priority(o,probabilities,combo,reason)
   if planned!=combo:reserved=planned
   first=combo[0]
 free_slot=strategy.potion_to_free_slot(o)
 if free_slot is not None and o.cand_ints[first,0] in (3,4,11):first=free_slot
 branches=strategy.map_branches(o)
 routes=strategy.route_advice(o,probabilities,branches,
    lambda j:VOC[o.tok_ints[j,1]].split(':')[-1],lambda j:token_name(o,j)) if branches else None
 if routes:first=routes[0]
 priority=[first]+[int(i) for i in probabilities.argsort()[::-1] if i!=first]
 route=next((i for i in priority if i in branches),-1)
 forge=any(strategy.upgrade_hint(o,i) for i in priority)
 stage='재련' if forge else kinds[int(o.decision)]
 tips=[]
 if o.cand_ints[first,0]==12:tips.extend(event_tips(o,first))
 if finish:
  tips.append(f'이번 턴 마무리 예상 · {len(finish)}장  /  '+desc(o,first))
 if combo:
  pair=' → '.join(token_name(o,o.cand_ints[i,1]) for i in combo)
  tips.append(f'{pair} · {reason}')
  if reserved:tips.append('뽑은 뒤 재평가 · '+' → '.join(token_name(o,o.cand_ints[i,1]) for i in reserved))
 if forge:tips.append('강화 추천 · '+desc(o,first))
 if routes:tips.extend(routes[1])
 elif route>=0:tips.append('추천 경로  →  '+desc(o,route))
 if adjusted and not combo:tips.append('예상 손실 0 HP · 추가 방어 우선순위 낮춤')
 potion=strategy.potion_advice(o,probabilities,first,finish,lambda j:token_name(o,j),lambda i:desc(o,i))
 if potion:tips.append(potion)
 ranked=routes[2] if routes else []
 for i in ([] if routes else priority):
  f=o.cand_feats[i]
  detail=''
  if o.cand_ints[i,0]==12:
   detail=event_option(o,i)[1]
  elif forge:
   detail=strategy.upgrade_hint(o,i)
  elif coop and party_target(o,i) not in ('','나'):
   support=coop['block'].get(str(i))
   target=int(o.cand_ints[i,2])
   current=o.tok_feats[target,2]
   detail=f'아군 방어 {current:g}'
   if support:detail+=f' → {current+support:g} 예상'
   detail+='   ·   대상 변경 후 재평가' if f[8] else f'   ·   내 예상 손실 {f[10]:g} HP'
  elif o.decision==1 and o.cand_ints[i,0]==3:
   src=o.cand_ints[i,1]
   values=strategy.catalog().get(o.tok_ints[src,1],{}).get('vars',{})
   if f[8]>0:detail=f'방어 {f[8]:g}   턴 종료 시 손실 {f[10]:g} HP'
   elif 'Damage' in values:detail=f"기본 피해 {values['Damage']:g} · 적 효과에 따라 변동"
   else:detail='포션 사용 후 선택지 재평가'
  elif combo and i==first:
   cost=sum(int(o.tok_feats[o.cand_ints[j,1],0]) for j in combo)
   if len(combo)==1:
    detail=f'비용 {cost}/{int(o.tok_feats[0,6])} · 사용 후 다시 계산'
   else:
    stars=sum(max(0,int(o.tok_feats[o.cand_ints[j,1],2])) for j in combo)
    extra=f' · 별 {stars}' if stars else ''
    detail=f'연계 비용 {cost}/{int(o.tok_feats[0,6])}{extra}   이 카드만 쓰면 손실 {f[10]:g} HP'
  elif o.decision==1:
   detail=f'직접 피해 {f[6]:g}   방어 {f[8]:g}   턴 종료 시 손실 {f[10]:g} HP'
   if o.cand_ints[i,0]==2 and f[4]<=0 and f[6]<=0 and VOC[o.tok_ints[o.cand_ints[i,1],1]]=='CARD.BODY_SLAM':
    detail='현재 피해 0 · 방어를 먼저 쌓은 뒤 재평가'
   if f[7]>0:detail+='   · 처치 예상'
  elif o.decision==3:
   kind,source=map(int,o.cand_ints[i,:2])
   if kind==7 and source>=0:
    card=strategy.catalog().get(o.tok_ints[source,1])
    if card:detail=' · '.join(sorted(strategy.role(card)))
   elif kind==8 and desc(o,i)==LOC['SKIP']:
    detail=f'현재 덱 {int(o.tok_feats[0,12])}장 유지'
  weight=None if o.num_actions==1 and o.cand_ints[i,0]==11 else float(probabilities[i])
  ranked.append((desc(o,i),weight,detail))
 if o.decision==1:
  grouped={}
  for i,row in zip(priority,ranked):
   kind,source,target,*_=o.cand_ints[i]
   data=o.tok_feats[source].tobytes() if source>=0 else b''
   key=(row[0],row[2],int(target),data) if kind==2 else (int(i),)
   old=grouped.get(key,(row[0],0.,row[2]))
   grouped[key]=(row[0],old[1]+row[1],row[2])
  ranked=list(grouped.values())
 g=o.tok_feats[0]
 deck=int(g[12])
 head=f'{o.act+1}막   {o.floor}층    HP {o.hp}/{o.max_hp}    '+(f'에너지 {g[6]:g}' if o.in_combat else f'{o.gold} G    덱 {deck}장')
 if party:head=party+'   '+head
 detail=f'상태 가치 {v[0]:+.2f}   ·   {elapsed:.0f} ms   ·   어휘 밖 {o.header[14]}'
 if tips:detail='\n'.join(tips)+'\n'+detail
 if o.in_combat and not routes:detail+='\n동일 행동 비중 합계 · '+('마무리 수 우선' if finish else '연계 순서 반영' if combo else '개별 행동 기준')
 if o.decision==3:
  skip=sum(float(p[0,i]) for i in range(o.num_actions) if o.cand_ints[i,0]==8)
  detail+=f'\n카드 외 선택 합계 {skip:.1%}   ·   현재 덱 {deck}장'
 order,threat=(finish or combo,'') if finish or combo else strategy.sequence(o,first)
 if feedback is not None:
  estimate='협동 · 내 행동 기준' if coop else panel.estimate(o,v[0],feedback['sha'])
  feedback.update(order=order,mapChoice=route,estimate=estimate)
  feedback['panel']={
   'stage':stage,'party':party,'tips':tips,
   'rows':[{'name':name,'probability':percent(prob),'hint':hint,'spans':hint_spans(hint)}
           for name,prob,hint in ranked[:7 if routes else 5]],
   'plays':[desc(o,i) for i in order] if len(order)>1 else []
  }
 if len(order)>1:detail+='\n카드 예상 순서   '+'  →  '.join(desc(o,i).split('  →  ')[0] for i in order)
 if threat:detail+='\n'+threat
 for x in strategy.explain(o,first,LOC)[:5]:detail+='\n'+x
 return (head,stage,ranked,detail)
def worker(out,demo,stop=None,session=None):
 last=None;current=None;model=None;lastpath=None
 while not (stop and stop.is_set()):
  s={}
  try:
   if demo:
    char=demo;file=Path(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2]!='--check' else C.home(char)/'example-1.bin'
    key=file.stat().st_mtime_ns
   else:
    s=C.read(LIVE/'current.json',{})
    if session and s.get('session')!=session:
     time.sleep(.25)
     continue
    if time.time()-s.get('at',0)/1000>2 or s.get('status')!='ok':
     text=s.get('status') if time.time()-s.get('at',0)/1000<2 else '게임 연결 대기 · 모드 로드 확인'
     if last!=text:out.put(text);last=text
     time.sleep(.25);continue
    char=s['character'];file=LIVE/'live.bin';key=(s.get('session'),s['seq'],file.stat().st_mtime_ns)
   if char not in C.FILES:raise ValueError('지원하지 않는 캐릭터')
   path=C.active(char)
   if last==(key,path):
    if not demo and time.time()>refresh:
     feedback['expires']=int(time.time()*1000)+1500;C.write(LIVE/'advice.json',feedback);refresh=time.time()+.65
    time.sleep(.12);continue
   if current and current!=char:
    out.put('restart');return
   if lastpath!=path:
    out.put('모델 준비 중 · '+C.NAMES[char])
    if not current:C.init(char,'auto',2,.35);current=char
    model,_=C.load(path);lastpath=path;sha=C.digest(path)
   frame=file.read_bytes()
   if file.suffix=='.gz':
    import gzip
    frame=gzip.decompress(frame)
   if not demo and s.get('hash') and C.hashlib.sha256(frame).hexdigest()!=s['hash'].lower():time.sleep(.06);continue
   feedback={'sha':sha}
   result=analyze(model,frame,feedback)
   if not demo:
    check=C.read(LIVE/'current.json',{})
    if check.get('status')!='ok' or time.time()-check.get('at',0)/1000>2 or s.get('session')!=check.get('session') or s['seq']!=check.get('seq') or check.get('character')!=char:continue
    feedback['observedAt']=s['at']
    feedback['captureMs']=s.get('encodeMs')
    head,stage,rows,extra=result
    feedback['display']=[char,path.name,[head,stage,rows[:7 if stage=='지도' else 5],extra],feedback['estimate']]
    feedback.update(session=s.get('session',''),seq=s['seq'],expires=int(time.time()*1000)+1500)
    C.write(LIVE/'advice.json',feedback);refresh=time.time()+.65
    if (LIVE/'record-enabled').exists():
     folder=LIVE/'history';folder.mkdir(exist_ok=True)
     import gzip
     C.write(folder/f"{s['at']}-{char}.bin.gz",gzip.compress(frame))
     for old in sorted(folder.glob('*.bin.gz'))[:-500]:old.unlink(missing_ok=True)
   last=(key,path);out.put((char,path.name,result,feedback['estimate']))
  except Exception as e:
   if session:
    try:
     C.write(LIVE/'analysis-error.log',str(e).encode('utf8'))
     if s.get('session')==session:
      C.write(LIVE/'advice.json',dict(session=session,seq=s['seq'],
              expires=int(time.time()*1000)+1800,notice='AI 분석 재시도 중 · 분석 로그 확인'))
    except (OSError,KeyError):pass
   out.put('분석 대기 · '+str(e)[:100]);time.sleep(1)

def run_for_game(pid,session):
 import psutil
 try:game=psutil.Process(pid)
 except psutil.NoSuchProcess:return 0
 LIVE.mkdir(exist_ok=True,parents=True)
 stop=threading.Event()
 messages=queue.SimpleQueue()
 thread=threading.Thread(target=worker,args=(messages,None,stop,session),daemon=True)
 thread.start()
 try:
  while game.is_running():
   try:msg=messages.get(timeout=.4)
   except queue.Empty:
    if not thread.is_alive():return 1
    continue
   if msg=='restart':return 42
  return 0
 finally:
  stop.set()
  thread.join(timeout=2)

def live_display(frame):
 now=time.time()*1000
 if now-frame.get('at',0)>2000:return '게임 연결 대기 · 모드 로드 확인'
 if frame.get('status')!='ok':return frame.get('status','게임 연결 대기')
 advice=C.read(LIVE/'advice.json',{})
 if (advice.get('session')!=frame.get('session') or advice.get('seq')!=frame.get('seq')
     or advice.get('expires',0)<=now):
  return 'AI 분석 중'
 return advice.get('display') or advice.get('notice','AI 분석 중')
def storage_label(frame):
 if time.time()-frame.get('at',0)/1000>2:return '연결 대기'
 return {'normal':'일반 세이브 · 원본','modded':'모드 세이브'}.get(frame.get('storage'),'저장소 확인 중')

def remember_window(root):
 from ctypes import wintypes as win
 user=ctypes.windll.user32
 path=LIVE/'window-position.json'
 class Monitor(ctypes.Structure):
  _fields_=[('size',win.DWORD),('bounds',win.RECT),('work',win.RECT),
            ('flags',win.DWORD),('device',win.WCHAR*32)]
 monitors=[]
 @ctypes.WINFUNCTYPE(win.BOOL,win.HANDLE,win.HDC,ctypes.POINTER(win.RECT),win.LPARAM)
 def collect(handle,dc,rect,data):
  info=Monitor()
  info.size=ctypes.sizeof(info)
  if user.GetMonitorInfoW(win.HANDLE(handle),ctypes.byref(info)):monitors.append(info)
  return True
 user.EnumDisplayMonitors(None,None,collect,0)
 if not monitors:return
 root.update_idletasks()
 user.GetAncestor.restype=win.HWND
 hwnd=win.HWND(user.GetAncestor(win.HWND(root.winfo_id()),2))
 def bounds():
  rect=win.RECT()
  user.GetWindowRect(hwnd,ctypes.byref(rect))
  return rect
 def travel(area,rect):
  return (max(1,area.right-area.left-(rect.right-rect.left)),
          max(1,area.bottom-area.top-(rect.bottom-rect.top)))
 try:
  saved=C.read(path,{})
  if saved:
   primary=next((m for m in monitors if m.flags&1),monitors[0])
   area=next((m for m in monitors if m.device==saved['monitor']),primary).work
   dx,dy=travel(area,bounds())
   x=area.left+round(dx*min(1,max(0,saved['x'])))
   y=area.top+round(dy*min(1,max(0,saved['y'])))
   user.SetWindowPos(hwnd,None,x,y,0,0,0x0015)  # Keep window size, stacking and focus.
 except (OSError,KeyError,ValueError,TypeError):pass
 pending=None
 def save():
  nonlocal pending
  pending=None
  if root.state()!='normal':return
  rect=bounds()
  def overlap(m):
   r=m.bounds
   return max(0,min(r.right,rect.right)-max(r.left,rect.left))*max(0,min(r.bottom,rect.bottom)-max(r.top,rect.top))
  display=max(monitors,key=overlap)
  area=display.work
  dx,dy=travel(area,rect)
  try:C.write(path,dict(monitor=display.device,x=(rect.left-area.left)/dx,y=(rect.top-area.top)/dy))
  except OSError:pass
 def moved(event):
  nonlocal pending
  if event.widget!=root:return
  if pending:root.after_cancel(pending)
  pending=root.after(250,save)
 def close():
  save()
  root.destroy()
 root.bind('<Configure>',moved,add='+')
 root.protocol('WM_DELETE_WINDOW',close)

def main():
 import tkinter as tk
 root=tk.Tk();root.tk.call('tk','scaling',1.32);root.title('SpireLab • Overlay');root.geometry('475x545+36+100');root.minsize(350,165)
 LIVE.mkdir(exist_ok=True,parents=True)
 root.attributes('-topmost',True);root.attributes('-alpha',.94)
 bg='#101820';root.configure(bg=bg);mint='#7be0c2';white='#f2f6fa';gray='#a6b7c7'
 demo=sys.argv[1] if len(sys.argv)>1 else None
 q=queue.Queue()
 if demo:threading.Thread(target=worker,args=(q,demo),daemon=True).start()
 def label(parent,text='',clr=white,size=10,bold=False):
  w=tk.Label(parent,text=text,font=('Malgun Gothic',size,'bold' if bold else 'normal'),foreground=clr,bg=bg,anchor='w',justify='left',padx=13,pady=4);w.pack(fill='x');return w
 top=label(root,'SPIRE  /  LAB      ·      '+('기록 재생' if demo else '실시간')+'      F8  숨김',mint,10,True)
 title=label(root,'분석 준비 중',white,12,True)
 note=label(root,'행동 선택 확률   ·   클리어 확률 미산출',gray,9)
 body=tk.Frame(root,bg=bg);body.pack(fill='both',expand=True)
 detail=label(root,'',gray,9)
 foot=label(root,'',mint,9)
 scale=tk.Scale(root,from_=40,to=100,orient='horizontal',showvalue=0,command=lambda v:root.attributes('-alpha',int(v)/100),bg=bg,troughcolor='#324554',highlightthickness=0,width=6)
 scale.set(94);scale.pack(fill='x',padx=12,pady=4)
 if not demo:remember_window(root)
 hidden=False
 game_only=False
 previous=None
 def poll():
  nonlocal hidden,game_only,previous
  msg=None
  if not demo:
   try:
    frame=C.read(LIVE/'current.json',{})
    top.config(text=storage_label(frame)+'    ·    F7 게임만    ·    F8 전체 숨김')
    hide=bool(frame.get('hidden')) and time.time()-frame.get('at',0)/1000<2
    if hide!=hidden:
     hidden=hide
     if hidden:root.withdraw()
     elif not game_only:root.deiconify()
    latest=live_display(frame)
    if latest!=previous:
     previous=latest
     msg=latest
   except (OSError,ValueError):pass
  if not demo and ctypes.windll.user32.GetAsyncKeyState(0x76)&1 and not hidden:
   game_only=not game_only
   if game_only:root.withdraw()
   else:root.deiconify()
  if demo and ctypes.windll.user32.GetAsyncKeyState(0x77)&1:
   hidden=not hidden
   if hidden:root.withdraw()
   elif not game_only:root.deiconify()
  while not q.empty():msg=q.get()
  if msg is not None:
   for x in body.winfo_children():x.destroy()
   if isinstance(msg,str):
    title.config(text=msg);detail.config(text='');foot.config(text='')
   else:
    char,name,(head,stage,rows,extra),estimate=msg
    title.config(text=head);foot.config(text=C.NAMES[char]+'  ·  '+name)
    note.config(text=stage+'  ·  추천 비중     '+estimate)
    detail.config(text=extra)
    for j,(item,prob,hint) in enumerate(rows[:7 if stage=='지도' else 5]):
     row=tk.Frame(body,bg=bg);row.pack(fill='x',pady=1)
     color=mint if not j else white
     tk.Label(row,text=percent(prob),bg=bg,fg=PROBABILITY_INK,font=('Segoe UI',11,'bold'),padx=14).pack(side='right')
     label(row,f'{j+1}   {item}',color,12 if not j else 10,not j)
     if hint:
      line=tk.Frame(body,bg=bg)
      line.pack(fill='x',padx=13)
      for part in hint_spans(hint) or [dict(text=hint,color=gray)]:
       tk.Label(line,text=part['text'],fg=part['color'],bg=bg,font=('Malgun Gothic',9),
                borderwidth=0,padx=0,pady=0).pack(side='left')
  root.after(100,poll)
 root.after(50,poll)
 if '--check' in sys.argv:
  def finish():
   print(title.cget('text'),foot.cget('text'),len(body.winfo_children()),flush=True)
   root.destroy()
  root.after(10500,finish)
 root.mainloop()
if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]=='--game':
  raise SystemExit(run_for_game(int(sys.argv[2]),sys.argv[3]))
 main()
