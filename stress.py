"""Run in a separate installation only. Exercises subprocess recovery and compaction."""
import psutil,subprocess,sys,os,time,core as C,json,gzip
from pathlib import Path
assert (C.ROOT/'test-only').exists() and not (C.home('DEFECT')/'resume.ckpt').exists()
def waitfor(fn,timeout=150):
 start=time.monotonic()
 while time.monotonic()-start<timeout:
  if proc.poll()!=None:raise RuntimeError('unexpected exit')
  status=C.read('status.json',{})
  if fn(status):return status
  time.sleep(.2)
 raise TimeoutError()
proc=subprocess.Popen([sys.executable,'resume.py','train.py','train','--start','public','--char','DEFECT','--workers','4','--batch','128','--save','384','--steps','10000000000','--disk','2'])
try:
 before=waitfor(lambda s:s.get('saved',0)>0)
 Path('PAUSE').touch();paused=waitfor(lambda s:s.get('phase')=='일시 정지')
 time.sleep(1)
 assert C.read('status.json')['steps']==paused['steps'] and paused['goal']==10**10
 print('paused',paused['steps'],flush=True)
 Path('PAUSE').unlink();s=waitfor(lambda s:s.get('steps',0)>paused['steps'])
 children=psutil.Process(proc.pid).children(recursive=True)
 learners=[p for p in children if 'train.py' in p.cmdline() and not 'resume.py' in p.cmdline()]
 assert learners
 for learner in learners:
  try:learner.kill()
  except psutil.NoSuchProcess:pass
 print('simulated exit',s['steps'],flush=True)
 waitfor(lambda x:x.get('steps',0)>s['steps']+256)
 s=waitfor(lambda x:x.get('steps',0)>=12000,420)
 print('recovered',s['steps'],s['games'],s['updates'],flush=True)
finally:
 Path('STOP').touch();Path('PAUSE').unlink(missing_ok=True)
 proc.wait(timeout=60)
s=C.read('status.json')
assert s['steps']==s['saved'] and s['phase']=='저장 완료' and not C.read('autojob.json')
print('final',s,flush=True)
files=list(C.home('DEFECT').glob('trace-*'))
assert sum(p.stat().st_size for p in files)<=2*1024**2
print('trace',len(files),sum(p.stat().st_size for p in files))

