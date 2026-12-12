"""Synchronous PPO actor slots over a trusted, user-provided shared directory.
Only non-executable observations and actions are returned to the learner.
"""
from pathlib import Path
import core as C, train, argparse, time, gzip, json, base64, uuid, math, random
def packet(frame):return base64.b64encode(frame).decode('ascii')
def decode(s):return C.parse(base64.b64decode(s,validate=True))
def new_weight(m,cfg,folder):
 tag=uuid.uuid4().hex
 p=folder/(tag+'.model')
 C.save_model(p,m,cfg)
 return tag,C.digest(p)
def leader(a):
 root=Path(a.folder);root.mkdir(exist_ok=True,parents=True)
 C.init(a.char,a.device,2,.48);train.torch=C.torch;train.np=C.np
 h=C.home(a.char);h.mkdir(parents=True,exist_ok=True)
 C.torch.manual_seed(a.seed);random.seed(a.seed)
 m,cfg=C.load(C.active(a.char) if not a.resume else h/'cluster.ckpt')
 opt=C.torch.optim.AdamW(m.parameters(),lr=a.lr,foreach=False)
 updates=steps=games=0
 if a.resume:
  b=C.torch.load(h/'cluster.ckpt',map_location='cpu',weights_only=True);opt.load_state_dict(b['opt'])
  updates,steps,games=b['updates'],b['steps'],b['games']
 for epoch in range(a.rounds):
  tag,sha=new_weight(m,cfg,root)
  spec=dict(tag=tag,sha=sha,game=C.GAME,character=a.char,asc=a.asc,seed=a.seed,actors=a.actors,batch=a.batch,epoch=updates)
  C.write(root/'round.json',spec);t=time.monotonic();rows=[];tail={}
  try:
   for slot in range(a.actors):
    file=root/f'{tag}-{slot}.json.gz'
    while not file.exists():
     if time.monotonic()-t>a.timeout:raise TimeoutError('워커 시간 초과')
     if Path('STOP-CLUSTER').exists():raise InterruptedError()
     time.sleep(.3)
    with gzip.open(file,'rb') as f:payload=json.loads(f.read(128*1024*1024))
    if len(payload['rows'])!=a.batch or payload['sha']!=sha:raise ValueError('잘못된 배치')
    for raw,act,p,v,r,end in payload['rows']:
     obs=decode(raw)
     if not 0<=act<obs.num_actions or not 0<p<=1 or not math.isfinite(v+r):raise ValueError('잘못된 전이')
     rows.append((slot,obs,act,math.log(p),v,r,end));games+=int(end)
    tail[slot]=float(payload['last'])
   loss,n=train.update(m,opt,rows,tail);steps+=len(rows);updates+=n
   C.save_model(h/'cluster.ckpt',m,cfg,steps=steps,games=games,updates=updates,opt=opt.state_dict())
   C.save_model(h/'cluster.model',m,cfg)
   C.write(h/'cluster.json',dict(steps=steps,games=games,updates=updates,loss=loss,seconds=time.monotonic()-t,actors=a.actors))
   print(C.read(h/'cluster.json'),flush=True)
  finally:
   C.write(root/'round.json',dict(tag=tag,done=True,final=epoch+1==a.rounds))
   for p in [root/(tag+'.model')]+[root/f'{tag}-{i}.json.gz' for i in range(a.actors)]:p.unlink(missing_ok=True)
def actor(a):
 root=Path(a.folder);last=None;t=time.monotonic();pool=None
 try:
  while time.monotonic()-t<a.timeout:
   if Path('STOP-CLUSTER').exists():return
   info=C.read(root/'round.json',{})
   if info.get('done') and info.get('final') and last==info['tag']:return
   if not info or info.get('done') or last==info['tag']:time.sleep(.3);continue
   tag=info['tag'];c=info['character']
   if uuid.UUID(tag).hex!=tag or info['game']!=C.GAME or c not in C.FILES or not 0<=a.slot<info['actors']:raise ValueError('작업 규격 불일치')
   if pool is None:
    C.init(c,a.device,2,.25);pool=C.Pool(1,info['asc']);serial=0
    def new():
     nonlocal serial
     serial+=1
     return pool.request({0:f"DS{info['seed']}X{a.slot}Y{initial}Z{serial}"})[0]
    initial=info['epoch'];frame=new()
    C.torch.manual_seed(info['seed']+a.slot+initial)
   if c!=C.CHAR or info['asc']!=pool.asc:raise ValueError('워커를 다시 실행하세요.')
   p=root/(tag+'.model')
   if C.digest(p)!=info['sha']:raise ValueError('모델 해시 오류')
   m,_=C.load(p);rows=[]
   for _ in range(info['batch']):
    o=C.parse(frame);acts,probs,values=C.infer(m,[o],1.)
    nxt=pool.request({0:acts[0]})[0];q=C.parse(nxt)
    if q.stuck:raise ValueError('행동 중단')
    r=.025*(q.floor-o.floor)+.03*(q.combats_won-o.combats_won)+(.003*(q.hp-o.hp) if not q.done else (3 if q.victory else -1))
    rows.append([packet(frame),acts[0],float(probs[0,acts[0]]),values[0],r,q.done])
    frame=new() if q.done else nxt
   tail=C.infer(m,[C.parse(frame)])[2][0]
   C.write(root/f'{tag}-{a.slot}.json.gz',gzip.compress(json.dumps(dict(sha=info['sha'],rows=rows,last=tail)).encode()))
   print(tag,len(rows),flush=True);last=tag;t=time.monotonic()
  raise TimeoutError('학습기 대기 시간 초과')
 finally:
  if pool:pool.__exit__()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['leader','actor']);p.add_argument('folder')
 for k,v in dict(actors=2,slot=0,rounds=1,batch=64,timeout=300,asc=0,seed=101).items():p.add_argument('--'+k,type=int,default=v)
 p.add_argument('--char',choices=C.FILES,default='DEFECT');p.add_argument('--resume',action='store_true');p.add_argument('--lr',type=float,default=1e-6);p.add_argument('--device',default='auto',choices=['cpu','cuda','auto'])
 a=p.parse_args()
 if min(a.actors,a.rounds,a.batch,a.timeout)<1 or not 0<=a.asc<=10:raise ValueError()
 (leader if a.mode=='leader' else actor)(a)

