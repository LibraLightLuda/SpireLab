"""Floating read-only HUD. Only public, version-bound frames enter the policy."""
import core as C
import strategy,panel
from core import Path,os,sys,time
import re,threading,queue,ctypes,tkinter as tk
LIVE=Path(os.environ['LOCALAPPDATA'])/'SpireLab'
VOC=(C.OLD/'engine/catalog/vocab.txt').read_text('utf8').splitlines()
LOC={}
for file in ('cards','relics','potions','monsters','events','ancients','rest_site','rewards'):
 for key,value in C.read('runtime/res/localization/kor/'+file+'.json',{}).items():
  if key.endswith(('.title','.name')):LOC[key.rsplit('.',1)[0]]=re.sub(r'\[.*?\]','',value)
LOC.update(SKIP='건너뛰기',SKIP_CARD='건너뛰기',REROLL='다시 뽑기',SMITH='강화',HEAL='휴식',REST='휴식',CARD_REMOVAL='카드 제거',Monster='일반 전투',Elite='엘리트',Unknown='미지',Treasure='보물',RestSite='휴식처',Shop='상점',Boss='보스',CardReward='카드 보상',GoldReward='골드',PotionReward='포션',RelicReward='유물')
kinds='대기 전투 카드선택 카드보상 묶음 보상 이벤트 휴식처 상점 보물 미니게임 지도 종료'.split()
def desc(o,i):
 kind,a,b,key,_=map(int,o.cand_ints[i]);f=o.cand_feats[i]
 def tok(j):
  if j<0:return ''
  name=VOC[o.tok_ints[j,1]]
  entry=name.split(':')[-1] if ':' in name else name.partition('.')[2]
  return LOC.get(entry,entry)+('+' if o.tok_ints[j,0]==4 and o.tok_feats[j,3]>0 else '')
 src=tok(a) or LOC.get(VOC[key].split(':')[-1],'')
 raw=o.labels[i] if o.labels else ''
 if kind==18:return f"도구 {'대' if f[2] else '소'} · ({int(f[0])},{int(f[1])})"
 if kind==9:return f'카드 묶음 {int(f[0])+1}'
 if kind==15:return re.sub('[A-Za-z]+',lambda x:LOC.get(x[0],x[0]),raw)
 if kind==12:src=LOC.get(raw,LOC.get(raw.rsplit('.',1)[-1],src or raw.rsplit('.',1)[-1]))
 if kind==10 and raw in LOC:src=LOC[raw]
 if kind==13:src=LOC.get(raw,src)
 if kind==8:src=LOC.get(raw,src)
 if kind in (1,6,11,17):return {1:'턴 종료',6:'선택 확정',11:'계속 진행',17:'유물 건너뛰기'}[kind]
 if not src:src=raw or f'선택지 {i+1}'
 if kind in (2,3) and b>=0:
  src+='  →  '+tok(b)+' ('+str(int(o.tok_feats[b,0]))+' HP)'
 return {3:'포션 사용 · ',4:'포션 버리기 · ',14:'구입 · '}.get(kind,'')+src+(f'  {f[0]:g} G' if kind==14 else '')
def analyze(m,frame,feedback=None):
 o=C.parse(frame)
 t=time.perf_counter()
 ids,p,v=C.infer(m,[o])
 elapsed=(time.perf_counter()-t)*1000
 ranked=[]
 for i in p[0,:o.num_actions].argsort()[::-1]:
  f=o.cand_feats[i]
  detail=''
  if o.in_combat:
   detail=f'직접 피해 {f[6]:g}   방어 {f[8]:g}   턴 종료 시 손실 {f[10]:g} HP'
   if f[7]>0:detail+='   · 처치 예상'
  ranked.append((desc(o,i),float(p[0,i]),detail))
 if o.in_combat:
  grouped={}
  for i,row in zip(p[0,:o.num_actions].argsort()[::-1],ranked):
   kind,source,target,*_=o.cand_ints[i]
   data=o.tok_feats[source].tobytes() if source>=0 else b''
   key=(row[0],row[2],int(target),data) if kind==2 else (int(i),)
   old=grouped.get(key,(row[0],0.,row[2]))
   grouped[key]=(row[0],old[1]+row[1],row[2])
  ranked=list(grouped.values())
 g=o.tok_feats[0]
 deck=int(g[12])
 head=f'{o.act+1}막   {o.floor}층    HP {o.hp}/{o.max_hp}    '+(f'에너지 {g[6]:g}' if o.in_combat else f'{o.gold} G    덱 {deck}장')
 detail=f'상태 가치 {v[0]:+.2f}   ·   {elapsed:.0f} ms   ·   어휘 밖 {o.header[14]}'
 if o.in_combat:detail+='\n동일 행동 확률 합계 · 순위는 개별 행동 기준'
 if o.decision==3:
  skip=sum(float(p[0,i]) for i in range(o.num_actions) if o.cand_ints[i,0]==8)
  detail+=f'\n카드 외 선택 합계 {skip:.1%}   ·   현재 덱 {deck}장'
 order,threat=strategy.sequence(o,ids[0])
 if feedback is not None:
  feedback.update(order=order,estimate=panel.estimate(o,v[0],feedback['sha']))
 if len(order)>1:detail+='\n기본 카드 예상 순서   '+'  →  '.join(desc(o,i).split('  →  ')[0] for i in order)
 if threat:detail+='\n'+threat
 for x in strategy.explain(o,ids[0],LOC)[:5]:detail+='\n'+x
 return (head,kinds[int(o.decision)],ranked,detail)
def worker(out,demo,stop=None):
 last=None;current=None;model=None;lastpath=None
 while not (stop and stop.is_set()):
  try:
   if demo:
    char=demo;file=Path(sys.argv[2]) if len(sys.argv)>2 and sys.argv[2]!='--check' else C.home(char)/'example-1.bin'
    key=file.stat().st_mtime_ns
   else:
    s=C.read(LIVE/'current.json',{})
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
    feedback.update(session=s.get('session',''),seq=s['seq'],expires=int(time.time()*1000)+1500)
    C.write(LIVE/'advice.json',feedback);refresh=time.time()+.65
    if (LIVE/'record-enabled').exists():
     folder=LIVE/'history';folder.mkdir(exist_ok=True)
     import gzip
     C.write(folder/f"{s['at']}-{char}.bin.gz",gzip.compress(frame))
     for old in sorted(folder.glob('*.bin.gz'))[:-500]:old.unlink(missing_ok=True)
   last=(key,path);out.put((char,path.name,result,feedback['estimate']))
  except Exception as e:
   out.put('분석 대기 · '+str(e)[:100]);time.sleep(1)
def storage_label(frame):
 if time.time()-frame.get('at',0)/1000>2:return '연결 대기'
 return {'normal':'일반 세이브 · 원본','modded':'모드 세이브'}.get(frame.get('storage'),'저장소 확인 중')
def main():
 root=tk.Tk();root.tk.call('tk','scaling',1.32);root.title('SpireLab • Overlay');root.geometry('475x545+36+100');root.minsize(350,165)
 LIVE.mkdir(exist_ok=True,parents=True)
 if len(sys.argv)==1:(LIVE/'hide').unlink(missing_ok=True)
 root.attributes('-topmost',True);root.attributes('-alpha',.94)
 bg='#101820';root.configure(bg=bg);mint='#7be0c2';white='#f2f6fa';gray='#a6b7c7'
 demo=sys.argv[1] if len(sys.argv)>1 else None
 q=queue.Queue();threading.Thread(target=worker,args=(q,demo),daemon=True).start()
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
 def poll():
  if not demo and root.state()!='withdrawn':
   try:
    frame=C.read(LIVE/'current.json',{})
    top.config(text='SPIRE  /  LAB    ·    '+storage_label(frame)+'    ·    F8  숨김')
    watch=LIVE/'watch'
    if not watch.exists() or time.time()-watch.stat().st_mtime>1:watch.touch()
   except OSError:pass
  if ctypes.windll.user32.GetAsyncKeyState(0x77)&1:
   if root.state()=='withdrawn':root.deiconify()
   else:root.withdraw()
   if not demo:
    if root.state()=='withdrawn':(LIVE/'hide').touch()
    else:(LIVE/'hide').unlink(missing_ok=True)
  msg=None
  while not q.empty():msg=q.get()
  if msg is not None:
   for x in body.winfo_children():x.destroy()
   if msg=='restart':
    import subprocess
    subprocess.Popen([sys.executable,'overlay.py']);root.destroy();return
   if isinstance(msg,str):
    title.config(text=msg);detail.config(text='');foot.config(text='')
   else:
    char,name,(head,stage,rows,extra),estimate=msg
    title.config(text=head);foot.config(text=C.NAMES[char]+'  ·  '+name)
    note.config(text=stage+'  ·  행동 확률     '+estimate)
    detail.config(text=extra)
    for j,(item,prob,hint) in enumerate(rows[:5]):
     row=tk.Frame(body,bg=bg);row.pack(fill='x',pady=1)
     color=mint if not j else white
     tk.Label(row,text=f'{prob:.1%}',bg=bg,fg=color,font=('Segoe UI',11,'bold'),padx=14).pack(side='right')
     label(row,f'{j+1}   {item}',color,12 if not j else 10,not j)
     if j==0 and hint:label(body,hint,mint,9)
  root.after(100,poll)
 root.after(50,poll)
 if '--check' in sys.argv:
  def finish():
   print(title.cget('text'),foot.cget('text'),len(body.winfo_children()),flush=True)
   root.destroy()
  root.after(10500,finish)
 root.mainloop()
if __name__=='__main__':main()
