import core as C
from core import Path,os,time,json,gzip,sys
import argparse,ctypes,shutil,psutil,math,random
def cli():
 p=argparse.ArgumentParser()
 p.add_argument('mode',choices=['train','eval','branch','apply','verify','search'])
 p.add_argument('--char',choices=C.FILES,default='DEFECT')
 p.add_argument('--start',default='public',help='public / blank / resume / active / model file')
 for key,val in dict(asc=0,workers=4,steps=0,games=0,minutes=0,batch=128,save=2048,every=0,samples=8,threads=3,disk=2048,ram=16,idle=0,seed=42,at=0,horizon=18).items():p.add_argument('--'+key,type=int,default=val)
 p.add_argument('--device',choices=['auto','cpu','cuda'],default='auto')
 p.add_argument('--gpu',type=float,default=.65)
 p.add_argument('--lr',type=float,default=1e-6)
 p.add_argument('--auto',action='store_true')
 p.add_argument('--indefinite',action='store_true')
 return p.parse_args()
def idle():
 class Info(ctypes.Structure):_fields_=[('size',ctypes.c_uint),('tick',ctypes.c_uint)]
 x=Info(8,0);ctypes.windll.user32.GetLastInputInfo(ctypes.byref(x))
 return ((ctypes.windll.kernel32.GetTickCount()-x.tick)&0xffffffff)/1000
def update(m,opt,rows,last):
 # Truncated GAE with per-environment tails. Only completed decisions enter the batch.
 advantage={};returns=[]
 for i,o,a,lp,v,r,end in reversed(rows):
  nv=0 if end else last.get(i,0)
  adv=r+.997*nv-v+.997*.95*(0 if end else advantage.get(i,0))
  advantage[i]=adv;last[i]=v;returns.append((adv,adv+v))
 data=list(zip(rows,reversed(returns)))
 mean,std=np.array(returns)[:,0].mean(),np.array(returns)[:,0].std()
 losses=[]
 for epoch in range(2):
  random.shuffle(data)
  for j in range(0,len(data),32):
   chunk=data[j:j+32]
   def tensor(x):return torch.tensor(x,device=C.DEV,dtype=torch.float32)
   logits,value=C.forward(m,[x[0][1] for x in chunk])
   action=torch.tensor([x[0][2] for x in chunk],device=C.DEV)
   old=tensor([x[0][3] for x in chunk]);adv=tensor([x[1][0] for x in chunk])
   if std>1e-6:adv=(adv-float(mean))/(float(std)+1e-6)
   dist=torch.distributions.Categorical(logits=logits)
   ratio=(dist.log_prob(action)-old).exp()
   loss=-torch.minimum(adv*ratio,adv*ratio.clamp(.8,1.2)).mean()+.25*(value-tensor([x[1][1] for x in chunk])).square().mean()-.003*dist.entropy().mean()
   opt.zero_grad(set_to_none=True);loss.backward()
   torch.nn.utils.clip_grad_norm_(m.parameters(),.7,error_if_nonfinite=True);opt.step()
   losses.append(loss.item())
 return float(np.mean(losses)),len(losses)
def assess(m,pool,model,idx):
 n=a.samples;panel=f'{a.seed}P{idx}'
 t=time.monotonic()
 other=C.active(c)
 ref,_=C.load(other)
 b=C.evaluate(ref,pool,n,panel);del ref
 x=C.evaluate(m,pool,n,panel)
 better=n>=100 and x['ci95'][0]>b['ci95'][1]
 report=dict(game=C.GAME,char=c,asc=a.asc,panel=panel,time=time.time(),seconds=time.monotonic()-t,model=str(model),sha=C.digest(model),baseline=str(other),baseline_sha=C.digest(other),candidate=x,reference=b,better=better)
 C.write(h/'evaluation.json',report)
 with open(h/'evaluations.jsonl','a',encoding='utf8') as f:f.write(json.dumps({k:v for k,v in report.items() if k not in ('candidate','reference')}|{'wins':[x['wins'],b['wins']],'n':n})+'\n')
 if better and a.auto and model.parent==h and model.suffix=='.model':
  name=h/'best.model';C.save_model(name,m,cfg)
  # Activate a versioned copy so that the previous active file remains unchanged.
  C.deploy(c,model)
 print(json.dumps(report),flush=True)
def check_limits():
 if shutil.disk_usage('.').free<1300*1024**2:raise OSError('체크포인트 공간 부족')
 if ram()>a.ram:raise MemoryError('프로세스 메모리 예산 초과')
def ram():
 me=psutil.Process()
 total=0
 for x in [me]+me.children(recursive=True):
  try:total+=x.memory_info().rss
  except (psutil.NoSuchProcess,psutil.AccessDenied):pass
 return total/2**30
def trim():
 files=sorted(h.glob('trace-*.gz'),key=lambda f:f.stat().st_mtime)
 size=sum(x.stat().st_size for x in files)
 for f in files:
  if size<=a.disk*1024**2:break
  size-=f.stat().st_size;f.unlink()
 keep={C.active(c).resolve(),(h/C.read(h/'previous.json',{'file':'none'})['file']).resolve()}
 for f in sorted(h.glob('step-*.model'),key=lambda f:f.stat().st_mtime)[:-4]:
  if f.resolve() not in keep:f.unlink()
def stable(frame):
 # Header[14] counts distinct vocabulary misses across every run since host startup.
 # It is diagnostic, not state. Check all remaining bytes including legal actions.
 return C.hashlib.sha256(frame[:56]+bytes(4)+frame[60:]).hexdigest()
def matches(slot,frame):
 if 'state_hash' in slot:return slot['state_hash']==stable(frame)
 if 'hash' not in slot:return True
 import struct
 for prior in range(0,64):
  for count in range(0,128):
   o=C.parse(frame)
   check=frame[:48]+struct.pack('<iii',o.combats_won+prior,o.steps,count)+frame[60:]
   if C.hashlib.sha256(check).hexdigest()==slot['hash']:
    print('legacy SHA verified; prior host combats',prior,'OOV',count,'->',o.header[14],flush=True)
    return True
 return False
def train():
 global cfg
 opt=torch.optim.AdamW(m.parameters(),lr=a.lr,foreach=False)
 run=str(time.time_ns());s=dict(steps=0,games=0,wins=0,updates=0,engine=0,elapsed=0,floors=0,combats=0,errors=0,serial=0,run=run,loss=None)
 slots={};saved=evaluated=0
 ck=h/'resume.ckpt';prev=h/'previous.ckpt'
 if a.start=='resume':
  b=torch.load(path,map_location='cpu',weights_only=True)
  opt.load_state_dict(b['optimizer']);s=b['stats'];slots=b['slots']
  if any(getattr(a,k)!=b['settings'][k] for k in ('asc','workers','seed','char')):raise ValueError('복구 시 캐릭터, 승천, 시드와 워커 수를 일치시켜 주세요.')
  torch.set_rng_state(b['rng']);random.setstate(b['random'])
  if C.DEV=='cuda' and b['cuda'] is not None:torch.cuda.set_rng_state(b['cuda'])
  s['recovered']=False;saved=s['steps'];evaluated=s.get('evaluated',0);del b
 def checkpoint():
  nonlocal saved
  check_limits()
  if ck.exists() and (path!=prev or s.get('recovered')):
   tmp=h/'previous.partial';shutil.copyfile(ck,tmp);C.replace(tmp,prev)
  C.save_model(ck,m,cfg,optimizer=opt.state_dict(),stats=s,slots=slots,rng=torch.get_rng_state(),random=random.getstate(),cuda=torch.cuda.get_rng_state() if C.DEV=='cuda' else None,settings=vars(a))
  saved=s['steps'];s['recovered']=True
  C.write(h/'settings.json',vars(a))
  C.write(h/'owner.json',dict(token=os.environ.get('SPIRELAB_JOB',''),run=s['run']))
  return export()
 def export():
  f=h/f"step-{s['run']}-{s['steps']}.model"
  if not f.exists():C.save_model(f,m,cfg,step=s['steps'])
  C.write(h/'latest.json',{'file':f.name});trim()
  return f
 def status(state):
  elapsed=max(.001,s['elapsed'])
  speed=s['steps']/elapsed
  C.write('status.json',dict(**s,char=c,asc=a.asc,device=C.DEV,phase=state,saved=saved,rate=speed,gps=s['games']/elapsed,ram=ram(),gpu=(torch.cuda.memory_allocated()/2**30 if C.DEV=='cuda' else 0),cpu=psutil.cpu_percent(),free=shutil.disk_usage('.').free/2**30,eta=max(0,a.steps-s['steps'])/speed if a.steps and speed else None,goal=a.steps))
 def done():
  return (a.steps and s['steps']>=a.steps) or (a.games and s['games']>=a.games) or (a.minutes and s['elapsed']>=60*a.minutes) or Path('STOP').exists()
 def fresh():
  s['serial']+=1
  return dict(seed=f"TR{a.seed}X{s['serial']}",actions=[])
 if a.start=='resume' and os.environ.get('SPIRELAB_JOB'):C.write(h/'owner.json',dict(token=os.environ['SPIRELAB_JOB'],run=s['run']))
 status('엔진 준비 중')
 with C.Pool(a.workers,a.asc) as pool:
  if not slots:slots.update({i:fresh() for i in range(a.workers)})
  frames=pool.request({i:x['seed'] for i,x in slots.items()})
  for j in range(max(len(x['actions']) for x in slots.values())):
   frames.update(pool.request({i:x['actions'][j] for i,x in slots.items() if j<len(x['actions'])}))
  for i,x in slots.items():
   if not matches(x,frames[i]):raise ValueError('복원 관측이 다릅니다. 모델과 게임 버전을 확인하세요.')
  while not done():
   if Path('PAUSE').exists() or (a.idle and idle()<a.idle):
    if saved!=s['steps']:checkpoint()
    status('일시 정지');time.sleep(1);continue
   check_limits();t=time.monotonic();rows=[];trace=[];before=pool.calls
   limit=min(a.batch,a.steps-s['steps']) if a.steps else a.batch
   while len(rows)<limit and not done():
    ids=list(frames)[:min(limit-len(rows),a.games-s['games'] if a.games else a.workers)]
    if not ids:break
    obs=[C.parse(frames[i]) for i in ids]
    acts,probs,values=C.infer(m,obs,1.)
    response=pool.request(dict(zip(ids,acts)));resets={}
    for i,o,act,pr,v in zip(ids,obs,acts,probs,values):
     q=C.parse(response[i]);x=slots[i];x['actions'].append(act)
     if q.stuck or q.steps>10000:raise RuntimeError('중단된 시뮬레이션')
     r=.025*(q.floor-o.floor)+.03*(q.combats_won-o.combats_won)+(.003*(q.hp-o.hp) if not q.done else (3 if q.victory else -1))
     rows.append((i,o,act,math.log(max(float(pr[act]),1e-30)),v,r,q.done))
     s['steps']+=1
     if a.disk:
      trace.append([x['seed'],o.steps,o.floor,o.hp,o.gold,int(o.decision),o.cand_ints.tolist(),act,float(pr[act]),v,r,q.hp,q.gold,q.floor,int(q.victory) if q.done else None])
     if q.done:
      s['games']+=1;s['wins']+=int(q.victory);s['combats']+=q.combats_won;s['floors']+=q.floor
      slots[i]=fresh();resets[i]=slots[i]['seed']
    frames.update(response)
    if resets:frames.update(pool.request(resets))
    if Path('PAUSE').exists():break
   if not rows:break
   last=dict(zip(frames,C.infer(m,[C.parse(x) for x in frames.values()])[2]))
   s['loss'],updates=update(m,opt,rows,last);s['updates']+=updates
   s['elapsed']+=time.monotonic()-t;s['engine']+=pool.calls-before
   for i,x in slots.items():x['state_hash']=stable(frames[i]);x.pop('hash',None)
   if trace:
    shard=h/f"trace-{s['run']}-batch-{(s['steps']-1)//(1024*a.batch)}.jsonl.gz"
    payload=json.dumps([C.GAME,c,a.asc,s['updates']-updates,trace],separators=(',',':'))+'\n'
    with open(shard,'ab') as f:f.write(gzip.compress(payload.encode(),compresslevel=2))
    if shard.stat().st_size>=min(16,a.disk)*1024**2:
     C.replace(shard,h/f"trace-{s['run']}-part-{s['steps']}.jsonl.gz")
    trim()
   status('학습 중')
   if s['steps']-saved>=a.save or done():
    with open(h/'history.jsonl','a',encoding='utf8') as metric:
     metric.write(json.dumps(dict(s,char=c,asc=a.asc,time=time.time()))+'\n')
   if s['steps']-saved>=a.save or done():print(s['steps'],s['games'],s['updates'],s['loss'],flush=True)
   if a.every and s['steps']-evaluated>=a.every and not Path('STOP').exists():
    evaluated=s['evaluated']=s['steps'];f=checkpoint();status('새 시드로 평가 중')
    with C.Pool(a.workers,a.asc) as test:assess(m,test,f,evaluated)
   elif s['steps']-saved>=a.save:checkpoint()
  checkpoint();status('저장 완료')
def branch(pool):
 seed='BR'+str(a.seed);frames=pool.request({0:seed});hist=[]
 for _ in range(a.at):
  o=C.parse(frames[0]);act=C.infer(m,[o])[0][0];hist.append(act);frames=pool.request({0:act})
 if a.mode=='search':
  import tree,overlay
  report=tree.search(m,pool,seed,hist,a.samples,a.horizon,overlay.desc)
  report.update(sha=C.digest(path),asc=a.asc,character=c)
  C.write(h/'search.json',report);print(json.dumps(report,ensure_ascii=False));return
 o=C.parse(frames[0]);result=dict(sampling='paired branch salts + sampled policy',model=str(path),sha=C.digest(path),asc=a.asc,char=c,game=C.GAME,seed=seed,actions=hist,temperature=1.,choices=[])
 for i,label in enumerate(o.labels):
  x=C.evaluate(m,pool,a.samples,seed,hist,i,1.)
  x.pop('outcomes');result['choices'].append([label,x]);C.write(h/'branches.json',result);print(label,x,flush=True)
if __name__=='__main__':
 a=cli();c=a.char;h=C.home(c);h.mkdir(parents=True,exist_ok=True)
 if not (0<=a.asc<=10 and min(a.workers,a.batch,a.threads,a.samples,a.save,a.ram)>0 and 0<a.gpu<=1 and a.lr>0 and min(a.disk,a.idle,a.steps,a.games,a.minutes,a.every)>=0):raise ValueError('범위를 벗어난 설정')
 if a.mode=='search' and a.horizon<1:raise ValueError('탐색 깊이는 1 이상입니다.')
 if a.mode=='train' and not (a.indefinite or a.steps or a.games or a.minutes):raise ValueError('목표 또는 --indefinite 필요')
 import msvcrt
 lock=open('job.lock','a+b');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 for f in ('STOP','PAUSE'):Path(f).unlink(missing_ok=True)
 C.init(c,a.device,a.threads,a.gpu);torch=C.torch;np=C.np
 torch.manual_seed(a.seed);random.seed(a.seed)
 path={'public':C.public(c),'blank':C.public(c),'active':C.active(c),'resume':h/'resume.ckpt'}.get(a.start,Path(a.start))
 try:m,cfg=C.load(path,a.start=='blank')
 except Exception:
  if a.start!='resume':raise
  path=h/'previous.ckpt';m,cfg=C.load(path);print('이전 체크포인트로 복구')
 if a.mode=='train':
  try:train()
  except BaseException as exc:
   state=C.read('status.json',{});state['phase']='중단 · '+str(exc)[:120];C.write('status.json',state);raise
 elif a.mode=='apply':C.deploy(c,path);print(C.active(c))
 else:
  with C.Pool(a.workers,a.asc,True) as pool:
   if a.mode=='eval':assess(m,pool,path,0)
   elif a.mode in ('branch','search'):branch(pool)
   else:
    frames=pool.request({i:'QA'+str(i) for i in range(a.workers)})
    for j in range(24):
     obs=[C.parse(f) for f in frames.values()];actions,_,_=C.infer(m,obs)
     C.write(h/f'example-{int(obs[0].decision)}.bin',frames[0])
     frames=pool.request(dict(enumerate(actions)))
    print('verified',c,C.DEV,pool.calls)

