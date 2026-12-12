"""Local AlphaDefect interface. No game input. Python 3.13 / Windows."""
from pathlib import Path
import os,sys,json,hashlib,time,math,random,subprocess,threading,ctypes,gzip,shutil
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
ALPHA=ROOT/'vendor/alpha'
OLD=ALPHA/'game-v0.111.0'
GAME='v0.111.1'
FILES=dict(DEFECT='student_e_v165018',REGENT='regent_student_e8',SILENT='silent_ema_v26428',IRONCLAD='ironclad_ema_v24782',NECROBINDER='necrobinder_raw_v25875')
NAMES=dict(zip(FILES,['디펙트','리젠트','사일런트','아이언클래드 *','네크로바인더 *']))
VERS=dict(zip(FILES,[19,20,23,22,22]))
def write(p,x):
 p=Path(p); p.parent.mkdir(exist_ok=True,parents=True)
 tmp=p.with_suffix('.tmp'+str(os.getpid()))
 if isinstance(x,bytes):tmp.write_bytes(x)
 else:tmp.write_text(json.dumps(x,ensure_ascii=False,indent=1,allow_nan=False),'utf8')
 replace(tmp,p)
def replace(tmp,p):
 for i in range(20):
  try:os.replace(tmp,p);return
  except PermissionError:time.sleep(.05)
 os.replace(tmp,p)
def read(p,default=None):
 try:return json.loads(Path(p).read_text('utf-8-sig'))
 except FileNotFoundError:return default
def digest(path):
 with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def public(c):return ROOT/'models'/(FILES[c]+'.pt')
def home(c):return ROOT/'runs'/c
def active(c):
 return home(c)/read(home(c)/'active.json',{'file':str(public(c))})['file']
def deploy(c,path):
 p=Path(path).resolve()
 if p==public(c):name=str(public(c))
 else:
  if p.parent!=home(c) or not p.name.endswith('.model'):raise ValueError('모델 경로 오류')
  name=p.name
 h=home(c)
 write(h/'previous.json',read(h/'active.json',{'file':str(public(c))}))
 write(h/'active.json',dict(file=name,sha=digest(p)))
def init(c,device='cpu',threads=3,fraction=.65):
 global torch,np,env,parse,ModelConfig,PolicyValueNet,load_state,Ragged,collate_ragged,DEV,CHAR
 CHAR=c
 newer=c in ('IRONCLAD','NECROBINDER')
 sys.path.insert(0,str((ALPHA if newer else OLD)/'python'))
 import torch,numpy as np
 import sts2env.env as env
 from sts2env.protocol import parse
 from sts2rl.model import ModelConfig,PolicyValueNet,load_state
 from sts2rl.features import Ragged,collate_ragged
 env.DOTNET=ROOT/'dn/dotnet.exe'
 torch.set_num_threads(threads)
 DEV='cuda' if device=='auto' and torch.cuda.is_available() else ('cpu' if device=='auto' else device)
 if DEV=='cuda':torch.cuda.set_per_process_memory_fraction(fraction)
def load(path,blank=False):
 b=torch.load(path,map_location='cpu',weights_only=True)
 if 'lab' in b:
  if (b['lab'],b['character'],b['game'])!=(1,CHAR,GAME):raise ValueError('모델 버전 또는 캐릭터 불일치')
  cfg=b['cfg']
 else:
  if digest(path)!=read('weights.json')[CHAR]['sha']:raise ValueError('공개 모델 SHA-256 불일치')
  cfg=b['config']['model']
 m=PolicyValueNet(ModelConfig(**cfg)).eval()
 if not blank:
  if 'lab' in b:m.load_state_dict(b['state'])
  else:load_state(m,b['state'])
 return m.to(DEV),cfg
def save_model(p,m,cfg,**extra):
 tmp=p.with_suffix('.saving')
 torch.save(dict(lab=1,character=CHAR,game=GAME,cfg=cfg,state=m.state_dict(),**extra),tmp)
 replace(tmp,p)
def forward(m,obs):
 if any(o.stuck or o.num_actions<1 or o.header[0]!=VERS[CHAR] or o.tok_priv.any() for o in obs):
  raise ValueError('관측 형식, 비공개 정보 또는 행동 목록 오류')
 r=Ragged.from_obs(obs,np.ones(len(obs),dtype=np.int64))
 return m(collate_ragged(r,attend=m.cfg.macro_attend).to(DEV))
def infer(m,obs,temp=0,rng=None):
 with torch.no_grad():
  l,v=forward(m,obs)
  prob=(l/(temp or 1)).softmax(-1)
  ids=torch.multinomial(prob,1,generator=rng).flatten() if temp else l.argmax(1)
  return ids.tolist(),prob.cpu().numpy(),v.tolist()
def wilson(w,n):
 if not n:return [None,None]
 p=w/n;z=1.96;q=1+z*z/n;d=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))
 return [max(0,(p+z*z/(2*n)-d)/q),min(1,(p+z*z/(2*n)+d)/q)]
class Pool:
 def __init__(self,n,asc,labels=False):
  self.n=n;self.asc=asc;self.labels=labels;self.threads=ThreadPoolExecutor(n)
  self.ps=[];self.offset=[0]*n;self.calls=0;self.log=subprocess.DEVNULL
  self.dll=OLD/'engine/Sts2Headless/bin/Release/net9.0/Sts2Headless.dll'
  for i in range(n):self.ps.append(env._Process(self.dll,self.log))
 def __enter__(self):return self
 def __exit__(self,*a):
  for x in self.ps:
   try:x.p.stdin.close();x.p.terminate();x.p.wait(timeout=5)
   except (OSError,subprocess.TimeoutExpired):pass
  self.threads.shutdown(wait=False,cancel_futures=True);self.ps.clear()
 def request(self,ops):
  def one(i,op):
   p=self.ps[i]
   p.send(op if isinstance(op,dict) else dict(op='reset',character=CHAR,mode='run',seed=op,ascension=self.asc,labels=self.labels,loop_cut=True,privileged=False) if isinstance(op,str) else dict(op='step',action=int(op)))
   frame=p.recv()
   # This build of UiFlows counts cleared fights for the lifetime of the host.
   # Rebase on the first decision of each new full run.
   import struct
   combats=struct.unpack_from('<i',frame,48)[0]
   if isinstance(op,str):self.offset[i]=combats
   elif isinstance(op,dict) and op['op']=='reset':self.offset[i]=max(0,combats-int(op.get('base_combats',combats)))
   return frame[:48]+struct.pack('<i',combats-self.offset[i])+frame[52:]
  self.calls+=len(ops)
  fs=[self.threads.submit(one,i,x) for i,x in ops.items()]
  return {i:f.result(timeout=90) for i,f in zip(ops,fs)}
def evaluate(m,pool,n,seed,history=None,choice=None,temperature=0):
 """Paired seeds; a branch holds world fixed and samples continuation actions only."""
 wins=floors=steps=0;results=[]
 for k in range(0,n,pool.n):
  ids=range(min(pool.n,n-k))
  frames=pool.request({i:(seed if history is not None else f'EV{seed}X{k+i}') for i in ids})
  if history is not None:
   for a in history:frames=pool.request({i:a for i in ids})
   original={i:parse(f) for i,f in frames.items()}
   if any(np.isin(o.tok_ints[:,2],[16,17,18]).any() for o in original.values()):
    raise ValueError('공개된 드로우 순서를 보존할 수 없어 다른 분기 지점이 필요합니다.')
   frames=pool.request({i:dict(op='branch',salt=16001+k+i) for i in ids})
   for i,f in frames.items():
    o=parse(f)
    if o.hp!=original[i].hp or o.labels!=original[i].labels or o.cand_ints.tolist()!=original[i].cand_ints.tolist():raise ValueError('분기 후 공개 행동 불일치')
   frames=pool.request({i:choice for i in ids})
  gen=torch.Generator(device=DEV).manual_seed(8011+k)
  while frames:
   if Path('STOP').exists():raise InterruptedError('중단 요청')
   obs={i:parse(f) for i,f in frames.items()}
   for i,o in list(obs.items()):
    if o.stuck or o.steps>10000:raise RuntimeError('엔진 진행 실패')
    if o.done:
     wins+=int(o.victory);floors+=o.floor;steps+=o.steps;results.append((k+i,int(o.victory)))
     del obs[i]
   if not obs:break
   actions,_,_=infer(m,list(obs.values()),temperature,gen)
   frames=pool.request(dict(zip(obs,actions)))
 return dict(wins=wins,games=n,rate=wins/n,ci95=wilson(wins,n),avg_floor=floors/n,steps=steps,outcomes=[w for _,w in sorted(results)])

