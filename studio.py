import core as C
from core import Path,sys,os,subprocess,time,json
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
bg='#101721';panel='#192433';ink='#f2f6ff';soft='#a8b8cb';mint='#76e1bf';edge='#2d4057'
root=tk.Tk();root.tk.call("tk","scaling",1.32);root.title('SpireLab   /   전략 분석과 강화학습');root.geometry('1110x810');root.minsize(1030,780);root.configure(bg=bg)
font='Malgun Gothic';root.option_add('*Font',(font,10))
style=ttk.Style(root);style.theme_use('clam');style.configure('TCombobox',padding=4,fieldbackground=ink);style.configure('Horizontal.TProgressbar',troughcolor=edge,background=mint,borderwidth=0)
def block(p,color=panel):return tk.Frame(p,bg=color)
def label(p,s='',size=10,color=ink,bold=False,**kw):
 return tk.Label(p,text=s,bg=p.cget('bg'),fg=color,font=(font,size,'bold' if bold else 'normal'),anchor='w',justify='left',**kw)
def button(p,text,fn,primary=False):
 b=tk.Button(p,text=text,command=fn,bg=mint if primary else edge,fg=bg if primary else ink,activebackground='#c9f9e7',activeforeground=bg,relief='flat',bd=0,padx=12,pady=7,cursor='hand2',font=(font,10,'bold'))
 b.pack(side='left',padx=(0,6));return b
def row(p,space=6):
 f=block(p,p.cget('bg'));f.pack(fill='x',pady=space);return f
banner=row(root,16)
label(banner,'   SPIRE  /  LAB',18,mint,True).pack(side='left')
label(banner,'   개인 학습실     •     v0.111.1     /     AlphaDefect',11,soft).pack(side='left')
def launch(args):
 return subprocess.Popen([sys.executable,*args],creationflags=subprocess.CREATE_NO_WINDOW)
tools=block(banner,bg);tools.pack(side='right',padx=16)
import advanced
button(tools,'세이브 관리',lambda:launch(['saves.py']))
button(tools,'분석과 운영',lambda:advanced.dashboard(root,get,char,job))
button(tools,'기록 재생',lambda:launch(['overlay.py',char()]))
button(tools,'오버레이 열기',lambda:launch(['overlay.py']),True)
def open_guide(filename):
 p=C.ROOT/'guides'/filename
 try:os.startfile(p)
 except OSError:messagebox.showinfo('가이드 열기',f'가이드 파일을 확인하세요.\n{p}')
guide_button=ttk.Menubutton(tools,text='가이드')
guide_menu=tk.Menu(guide_button,tearoff=False)
guide_menu.add_command(label='오버레이 가이드',command=lambda:open_guide('overlay.html'))
guide_menu.add_command(label='학습 가이드',command=lambda:open_guide('training.html'))
guide_button.configure(menu=guide_menu)
guide_button.pack(side='left',padx=(4,0))
left=tk.Frame(root,bg=panel,padx=18,pady=12);left.pack(side='left',fill='y',padx=(20,12),pady=(0,18))
right=block(root,bg);right.pack(fill='both',expand=True,padx=(0,20),pady=(0,18))
label(left,'학습 설정',14,ink,True).pack(anchor='w',pady=(0,6))
fields={}
def field(p,key,title,val,values=None,w=12):
 f=block(p);f.pack(side='left',fill='x',expand=True,padx=(0,6))
 label(f,title,9,soft).pack(fill='x')
 v=tk.StringVar(value=str(val));fields[key]=v
 if values:b=ttk.Combobox(f,width=w,textvariable=v,values=values,state='readonly')
 else:b=tk.Entry(f,width=w+2,textvariable=v,bg=bg,fg=ink,insertbackground=ink,relief='flat',highlightthickness=1,highlightbackground=edge)
 b.pack(ipady=3,fill='x',pady=(3,0))
def get(k):return fields[k].get().strip()
def char():return list(C.FILES)[list(C.NAMES.values()).index(get('char'))]
line=row(left);field(line,'char','캐릭터   * 실험용','디펙트',list(C.NAMES.values()),17);field(line,'asc','승천',0,list(range(11)),7)
line=row(left);field(line,'start','시작 모델','공개 모델',['공개 모델','이어서 학습','적용 중','신규 초기화','가져온 모델'],14);field(line,'device','연산','auto',['auto','cuda','cpu'],10)
line=row(left);field(line,'target','종료 조건','누적 행동',['누적 행동','누적 게임','누적 분','무기한'],11);field(line,'amount','목표 수량',1000000,None,15)
line=row(left);field(line,'workers','워커',4,None,6);field(line,'threads','CPU 스레드',3,None,7);field(line,'batch','배치 행동',256,None,8)
line=row(left);field(line,'ram','RAM 중단 GB',16,None,7);field(line,'gpu','GPU 비율',.65,None,7);field(line,'disk','기록 MiB',2048,None,7)
line=row(left);field(line,'save','저장 간격',4096,None,7);field(line,'every','평가 간격',50000,None,7);field(line,'samples','평가 판수',16,None,7)
line=row(left);field(line,'seed','시드',42,None,7);field(line,'lr','학습률','1e-6',None,7);field(line,'idle','유휴 초',0,None,7)
auto=tk.BooleanVar(value=False)
tk.Checkbutton(left,text='100판 이상 평가에서 우세하면 자동 적용',bg=panel,fg=soft,selectcolor=bg,activebackground=panel,activeforeground=mint,variable=auto).pack(anchor='w',pady=4)
label(left,'평가 간격과 유휴 초는 0으로 끌 수 있습니다.\n재개 시 이전 설정의 워커·승천·시드를 복원합니다.',9,soft).pack(anchor='w')
process=None;imported='';lasttime=0;mode='';starttime=0;lastjob=''
def latest():
 h=C.home(char());return h/C.read(h/'latest.json',{'file':'missing'})['file']
def job(args,title):
 global process,mode,starttime
 if process and process.poll() is None:return messagebox.showinfo('실행 중','작업이 이미 진행 중입니다.')
 mode=title;starttime=time.time()
 if title=='학습':args=['resume.py']+args
 with open('job.log','wb') as f:process=subprocess.Popen([str(C.ROOT/'.venv/Scripts/python.exe'),*args],stdout=f,stderr=f,creationflags=subprocess.CREATE_NO_WINDOW)
 state.config(text=title+' 준비 중')
def run(task):
 try:
  c=char();source={'공개 모델':'public','신규 초기화':'blank','이어서 학습':'resume','적용 중':'active','가져온 모델':imported}[get('start')]
  if task=='train' and source=='resume':
   old=C.read(C.home(c)/'settings.json')
   if not old:raise ValueError('저장한 학습이 없습니다.')
   for k in ['asc','workers','seed']:fields[k].set(str(old[k]))
  if task=='eval':source=imported if get('start')=='가져온 모델' else str(latest())
  if task=='branch':source='active'
  if not source or (source not in ['public','blank','resume','active'] and not Path(source).exists()):raise ValueError('선택한 모델 파일이 없습니다.')
  args=['train.py',task,'--char',c,'--start',source]
  for k in 'asc workers threads device batch ram gpu disk save every samples lr idle seed at'.split():args+=['--'+k,get(k)]
  if task=='train':
   if source!='resume' and (C.home(c)/'resume.ckpt').exists() and not messagebox.askyesno('새 학습','현재 캐릭터의 재개 지점이 교체됩니다. 새 학습을 시작할까요?'):return
   target={'누적 행동':'steps','누적 게임':'games','누적 분':'minutes','무기한':'indefinite'}[get('target')]
   args+=['--'+target]
   if target!='indefinite':args+=[str(int(get('amount').replace(',','')))]
   if auto.get():args+=['--auto']
  job(args,{'train':'학습','eval':'동일 시드 평가','branch':'선택지 비교'}[task])
 except Exception as exc:messagebox.showerror('설정 확인',str(exc))
def pause():
 p=Path('PAUSE')
 if p.exists():p.unlink()
 else:p.touch()
line=row(left,10);button(line,'학습 시작',lambda:run('train'),True);pb=button(line,'일시 정지',pause);button(line,'저장 후 중단',lambda:Path('STOP').touch())
state=label(right,'준비 완료',14,mint,True);state.pack(fill='x')
bar=ttk.Progressbar(right,maximum=100);bar.pack(fill='x',pady=10)
cells=[]
for titles in [('누적 행동','완료 게임','행동 / 초'),('모델 업데이트','학습 승률','평균 도달 층')]:
 line=row(right,3)
 for title in titles:
  cell=tk.Frame(line,bg=panel,padx=12,pady=8);cell.pack(side='left',expand=True,fill='both',padx=(0,6))
  label(cell,title,9,soft).pack(anchor='w');v=label(cell,'—',16,ink,True,width=12);v.pack(anchor='w');cells.append(v)
metrics=label(right,'',10,soft);metrics.pack(fill='x',pady=9)
label(right,'모델과 비교 실험',13,ink,True).pack(anchor='w')
active=label(right,'',10,mint);active.pack(fill='x',pady=4)
def apply(which):
 h=C.home(char())
 p={'public':C.public(char()),'previous':h/C.read(h/'previous.json',{'file':'missing'})['file'],'current':Path(imported) if get('start')=='가져온 모델' else latest()}[which]
 if not p.is_file():return messagebox.showerror('모델','파일이 없습니다.')
 if which!='current' or messagebox.askyesno('수동 적용','평가 우위와 관계없이 선택한 모델을 적용할까요?'):job(['train.py','apply','--char',char(),'--start',str(p)],'모델 적용')
def exchange(do_import):
 global imported
 if do_import:
  p=filedialog.askopenfilename(filetypes=[('SpireLab','*.model')])
  if p:
   h=C.home(char());h.mkdir(exist_ok=True,parents=True)
   dest=h/('import-'+C.digest(p)[:12]+'.model')
   if Path(p).resolve()!=dest:C.shutil.copyfile(p,dest)
   imported=str(dest);fields['start'].set('가져온 모델')
 elif latest().exists():
  p=filedialog.asksaveasfilename(defaultextension='.model')
  if p:C.shutil.copyfile(latest(),p)
line=row(right);button(line,'공개 모델 설치',lambda:job(['fetch.py',char()],'모델 설치'));button(line,'가져오기',lambda:exchange(True));button(line,'최근 모델 내보내기',lambda:exchange(False));button(line,'폴더 열기',lambda:os.startfile(str(C.home(char()))))
line=row(right);button(line,'최근 모델 평가',lambda:run('eval'));button(line,'선택 모델 적용',lambda:apply('current'),True);button(line,'이전 모델',lambda:apply('previous'));button(line,'공개 모델 복원',lambda:apply('public'))
report=label(right,'',10,soft);report.pack(fill='x',pady=5)
line=row(right);line.configure(bg=panel);field(line,'at','분기할 행동 번호 · 0부터',0,None,12);button(line,'선택지 비교',lambda:run('branch'));button(line,'결과 보기',lambda:os.startfile(str(C.home(char())/'branches.json')) if (C.home(char())/'branches.json').exists() else None)
label(right,'작업 로그',10,soft).pack(anchor='w',pady=(6,3))
log=tk.Text(right,height=5,bg='#0b111a',fg='#c4d5e7',font=('Consolas',10),wrap='word',relief='flat',padx=10,pady=8);log.pack(fill='both',expand=True)
def poll():
 global process
 try:
  s=C.read('status.json',{});g=s.get('games',0);n=s.get('steps',0);goal=s.get('goal',0);eta=s.get('eta')
  if process and process.poll()!=None:
   state.config(text=mode+(' 완료' if not process.returncode else ' 중단 · 로그 확인'));process=None
  elif (not process and not mode) or (mode=='학습' and process and s and Path('status.json').stat().st_mtime>=starttime):
   state.config(text=f"{s.get('char','')}   {s.get('phase','준비 완료')}    "+(f'{100*n/goal:.2f} %' if goal else ''))
  bar['value']=min(100,100*n/goal) if goal else 0
  for cell,v in zip(cells,[f'{n:,}',f'{g:,}',f"{s.get('rate',0):,.1f}",f"{s.get('updates',0):,}",f"{s.get('wins',0)/g:.1%}" if g else '—',f"{s.get('floors',0)/g:.1f}" if g else '—']):cell.config(text=v)
  metrics.config(text=f"마지막 저장 {s.get('saved',0):,}   ·   손실 {s.get('loss') or 0:.4f}   ·   {s.get('gps',0):.3f} 게임/초   ·   남은 연산 {eta/60:,.1f}분" if eta!=None else '목표 행동 기준 예상 시간 없음')
  metrics.config(text=metrics.cget('text')+f"\nCPU {s.get('cpu',0):.0f}%    RAM {s.get('ram',0):.1f} GB    {s.get('device','')} {s.get('gpu',0):.2f} GB    디스크 여유 {s.get('free',0):.0f} GB")
  pb.config(text='재개' if Path('PAUSE').exists() else '일시 정지')
  h=C.home(char());h.mkdir(parents=True,exist_ok=True)
  active.config(text='적용 중    '+C.active(char()).name+'    /    '+('설치됨' if C.public(char()).exists() else '설치 필요'))
  e=C.read(h/'evaluation.json')
  if e:
   def metric(x):return f"{x['wins']}/{x['games']} ({x['ci95'][0]:.0%}–{x['ci95'][1]:.0%})"
   report.config(text=f"최근 평가   A{e['asc']}   {Path(e['model']).name}   ·   95% 구간\n후보 {metric(e['candidate'])}     기준 {metric(e['reference'])}     "+('우세' if e['better'] else '우세 미확인'))
  else:report.config(text='저장된 평가 없음\n학습과 분리한 시드로 적용 모델과 비교합니다.')
  logname='training.log' if mode=='학습' and Path('training.log').exists() else 'job.log'
  if Path(logname).exists():
   with open(logname,'rb') as f:f.seek(max(0,os.fstat(f.fileno()).st_size-1800));text=f.read().decode('utf8','replace')
   if text!=log.get('1.0','end-1c'):log.delete('1.0','end');log.insert('end',text);log.see('end')
 finally:root.after(800,poll)
root.after(20,poll)
if '--check' in sys.argv:advanced.dashboard(root,get,char,job);root.after(1200,lambda:(print(root.winfo_reqheight(),root.winfo_reqwidth(),state.cget('text')),root.destroy()))
root.mainloop()
