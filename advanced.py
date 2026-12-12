from pathlib import Path
import core as C, tkinter as tk, time,sys,subprocess,os,winreg
from tkinter import ttk,messagebox,filedialog
import resume
def dashboard(root,get,char,job):
 win=tk.Toplevel(root);win.title('SpireLab   /   분석과 운영');win.geometry('855x720')
 book=ttk.Notebook(win);book.pack(fill='both',expand=True,padx=16,pady=16)
 def page(label):
  f=ttk.Frame(book,padding=16);book.add(f,text='  '+label+'  ');return f
 def text(f,s):ttk.Label(f,text=s,wraplength=740,justify='left').pack(anchor='w',pady=(6,8))
 def btn(f,s,fn):ttk.Button(f,text=s,command=fn).pack(anchor='w',pady=4)
 panel=page('캐릭터별 실측')
 text(panel,'공개 모델 또는 적용한 모델의 별도 시드 평가입니다. 동일 시드는 한 번만 집계합니다.')
 grid=ttk.Treeview(panel,show='headings',columns=('c','a','w','p','ci','f','s'),height=13)
 for k,n,w in zip(grid['columns'],['캐릭터','승천','승리 / 판수','승률','95% 구간','층 평균','행동/초'],[140,60,100,80,135,85,95]):
  grid.heading(k,text=n);grid.column(k,width=w,anchor='center')
 grid.pack(fill='x')
 def refresh():
  if not win.winfo_exists():return
  grid.delete(*grid.get_children())
  for c in C.FILES:
   groups={}
   active=C.read(C.home(c)/'active.json',{}).get('sha',C.read('weights.json')[c]['sha'])
   for path in C.home(c).glob('panel-*.json'):
    p=C.read(path)
    if p['sha']!=active or p['game']!=C.GAME:continue
    group=groups.setdefault(p['asc'],{})
    for e in p['episodes']:group[e['seed']]=e,p['sps']
   for a,r in sorted(groups.items()):
    n=len(r);w=sum(e['win'] for e,s in r.values())
    if n==0:continue
    low,high=C.wilson(w,n)
    grid.insert('','end',values=(C.NAMES[c],a,f'{w} / {n}',f'{w/n:.1%}',f'{low:.0%} ~ {high:.0%}',f"{sum(e['floor'] for e,s in r.values())/n:.1f}",f'{sum(s for _,s in r.values())/n:.0f}'))
  win.after(6000,refresh)
 refresh()
 text(panel,'메인 화면에서 캐릭터, 승천, 워커, 시드, 평가 판수를 선택하세요. 표본은 오버레이의 클리어 빈도 추정에도 사용됩니다.')
 def measure():
  Path('STOP-PANEL').unlink(missing_ok=True)
  job(['panel.py',char(),get('asc'),get('samples'),'--workers',get('workers'),'--seed',get('seed')],'승률 측정')
 btn(panel,'현재 조건으로 평가',measure);btn(panel,'평가 중단',lambda:Path('STOP-PANEL').touch())
 search=page('여러 턴 탐색')
 text(search,'실험용 헤드리스 게임을 선택한 행동 번호까지 재생합니다. 각 표본은 숨은 미래를 다시 추첨합니다. 메인 화면의 시드와 분기 번호, 평가 판수, 워커 설정을 사용합니다.')
 horizon=tk.StringVar(value='20')
 text(search,'분기당 최대 행동 수');ttk.Entry(search,textvariable=horizon).pack(anchor='w')
 def run():
  job(['train.py','search','--char',char(),'--start','active','--workers',get('workers'),'--asc',get('asc'),'--at',get('at'),'--samples',get('samples'),'--seed',get('seed'),'--horizon',horizon.get()],'여러 턴 탐색')
 btn(search,'PUCT 탐색 시작',run)
 summary=tk.Text(search,height=17,bg='#152232',fg='#eef5ff',wrap='word',padx=16,pady=16)
 def show():
  summary.delete('1.0','end');r=C.read(C.home(char())/'search.json',{})
  if not r:summary.insert('end','해당 캐릭터의 탐색 기록이 없습니다.');return
  summary.insert('end',f"{r['character']}   A{r['asc']}   {r['seed']}   {len(r['history'])}번째 행동 이후\n{r['samples']}표본   ·   {r['sim_actions']}행동   ·   최대 {r['max_turns']}회 턴 종료\n\n")
  for entry in sorted(r['choices'],key=lambda x:-x['visits']):
   u=entry['utility'];score='미측정' if u is None else f'{u:+.3f}'
   summary.insert('end',f"{entry['label']}    방문 {entry['visits']}    평균 효용 {score}\n")
  summary.insert('end','\n한 표본의 진행 예시\n'+' → '.join(r['example'][2]))
 btn(search,'최근 탐색 결과 읽기',show);summary.pack(fill='both',expand=True,pady=6);show()
 text(search,'효용은 승패, 체력 변화, 진행도와 가치망으로 계산합니다. 방문 횟수와 효용은 승률과 구분됩니다.')
 boss=page('보스 대비')
 text(boss,'전투 밖에서 확인한 덱과 체력으로 현재 막의 보스전을 다시 시작합니다. 카드 보상별로 같은 시드를 사용합니다. 추가 유물과 포션, 부여 효과는 제외한 덱 비교 실험입니다.')
 def compare(source):
  job(['matchup.py',char(),source,'--samples',get('samples'),'--workers',get('workers')],'보스전 실험')
 btn(boss,'현재 게임의 보상 선택지 실험',lambda:compare('live'))
 btn(boss,'기록 예시로 실험',lambda:compare('example'))
 desc=ttk.Label(boss,justify='left');desc.pack(anchor='w',pady=24)
 def showboss():
  if not win.winfo_exists():return
  r=C.read(C.home(char())/'boss.json')
  if r:
   lines=[f"{r['char']}  /  A{r['asc']}  /  {r['boss']}   ·   시작 체력 {r['hp']}\n"]
   for row in r['results']:
    lo,hi=row['ci'];lines.append(f"{row['label']}     승리 {row['w']}/{row['n']}     95% 구간 {lo:.0%}~{hi:.0%}     평균 잔여 HP {row['hp']:.1f}")
   desc.config(text='\n\n'.join(lines))
  else:desc.config(text='아직 실험 결과가 없습니다.')
  win.after(1800,showboss)
 showboss()
 text(boss,'표본이 적으면 오차가 큽니다. 사망한 경우 잔여 HP는 0입니다. 최종 런 클리어 확률과는 구분하세요.')
 ops=page('복구와 백업')
 text(ops,'학습이 비정상 종료되면 동일한 학습의 최근 체크포인트로 3번까지 재시도합니다. Windows 로그인 시 복구는 아래에서 직접 켤 수 있습니다. 정상 종료한 작업은 자동 재개되지 않습니다.')
 enabled=False
 try:
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as key:enabled=bool(winreg.QueryValueEx(key,'SpireLabResume')[0])
 except FileNotFoundError:pass
 flag=tk.BooleanVar(value=enabled)
 ttk.Checkbutton(ops,text='로그인 시 중단된 학습 이어하기',variable=flag,command=lambda:resume.startup(flag.get())).pack(anchor='w')
 text(ops,'SpireLab만 켜면 일반 세이브를 그대로 씁니다. 게임 내 삭제도 원본에 반영됩니다.\n다른 모드와 함께 쓰면 모드 세이브를 사용합니다. 백업 전 게임을 종료하세요.')
 btn(ops,'세이브 관리 열기',lambda:subprocess.Popen([sys.executable,'saves.py']))
 btn(ops,'학습 로그 열기',lambda:os.startfile('training.log') if Path('training.log').exists() else messagebox.showinfo('기록','감독 학습 기록 없음'))
 btn(ops,'실시간 진단 폴더',lambda:os.startfile(Path(os.environ['LOCALAPPDATA'])/'SpireLab') if (Path(os.environ['LOCALAPPDATA'])/'SpireLab').exists() else None)
 live=Path(os.environ['LOCALAPPDATA'])/'SpireLab'
 live.mkdir(exist_ok=True,parents=True);marker=live/'record-enabled'
 record=tk.BooleanVar(value=marker.exists())
 ttk.Checkbutton(ops,text='공개 관측 최대 500개 로컬 저장',variable=record,command=lambda:marker.touch() if record.get() else marker.unlink(missing_ok=True)).pack(anchor='w',pady=10)
 def replay():
  p=filedialog.askopenfilename(initialdir=live/'history',filetypes=[('SpireLab','*.bin.gz *.bin')])
  if p:
   name=next((c for c in C.FILES if c in Path(p).name.upper()),char())
   subprocess.Popen([sys.executable,'overlay.py',name,p])
 btn(ops,'실제 전투 기록 재생',replay)
 group=page('분산 학습')
 text(group,'신뢰하는 사용자 전용 공유 폴더에서 실행합니다. 한 PC는 학습기, 나머지는 0부터 시작하는 고유 번호를 가진 워커입니다. 모든 PC에 게임과 SpireLab을 설치하세요. 폴더를 외부에 공개하지 마세요.')
 path=tk.StringVar();ttk.Entry(group,textvariable=path,width=64).pack(anchor='w')
 btn(group,'공유 폴더 지정',lambda:path.set(filedialog.askdirectory()))
 def option(s,v):
  text(group,s);x=tk.StringVar(value=v);ttk.Entry(group,textvariable=x).pack(anchor='w');return x
 workers=option('참여 워커 수','2');rounds=option('학습 라운드','10');slot=option('이 PC의 워커 번호','0')
 def begin(role):
  if not path.get() or not Path(path.get()).is_dir():return messagebox.showerror('공유 폴더','폴더를 선택하세요.')
  Path('STOP-CLUSTER').unlink(missing_ok=True)
  job(['cluster.py',role,path.get(),'--actors',workers.get(),'--slot',slot.get(),'--rounds',rounds.get(),'--char',char(),'--asc',get('asc'),'--device',get('device'),'--batch',get('batch'),'--seed',get('seed')],'분산 학습')
 btn(group,'중앙 학습기로 시작',lambda:begin('leader'));btn(group,'워커로 시작',lambda:begin('actor'));btn(group,'이 PC 중단',lambda:Path('STOP-CLUSTER').touch())
 text(group,'결과는 중앙 PC의 runs/캐릭터/cluster.model입니다. 가져오기 후 평가와 적용이 가능합니다.')

