"""Opt-in Windows sign-in recovery. A stale job may never claim a prior run."""
import core as C
import subprocess,time,sys,os,winreg,msvcrt,uuid
from pathlib import Path
def startup(enable):
 with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run') as reg:
  if enable:winreg.SetValueEx(reg,'SpireLabResume',0,winreg.REG_SZ,subprocess.list2cmdline([str(Path(sys.executable).with_name('pythonw.exe')),str(C.ROOT/'resume.py')]))
  else:
   try:winreg.DeleteValue(reg,'SpireLabResume')
   except FileNotFoundError:pass
def launch(args):
 lock=open('supervisor.lock','a+b');msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
 boot=not args
 if boot:
  spec=C.read('autojob.json')
  if not spec or Path('STOP').exists():return
  args=spec['args']
 if args[:2]!=['train.py','train']:raise ValueError('training only')
 char=args[args.index('--char')+1]
 if char not in C.FILES:raise ValueError('invalid character')
 h=C.home(char);ck=h/'resume.ckpt'
 if not boot:
  spec=dict(args=args,created=time.time_ns(),resume=args[args.index('--start')+1]=='resume',token=uuid.uuid4().hex)
  C.write('autojob.json',spec)
 os.environ['SPIRELAB_JOB']=spec['token']
 for i in range(4):
  if i or boot:
   if Path('STOP').exists():return
   if not ck.exists() or C.read(h/'owner.json',{}).get('token')!=spec['token']:raise RuntimeError('이 작업의 안전한 복구 지점이 없습니다. 수동 재개를 선택하세요.')
   args[args.index('--start')+1]='resume'
  logpath=Path('training.log')
  if logpath.exists() and logpath.stat().st_size>32*1024**2:os.replace(logpath,'training.previous.log')
  with open(logpath,'ab') as log:
   log.write(f'launch {char}, attempt {i}, resume {i>0 or boot}\n'.encode());log.flush()
   code=subprocess.call([str(Path(sys.executable).with_name('python.exe')),*args],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
  if not code or Path('STOP').exists():
   C.write('autojob.json',{});return
  if i<3:time.sleep(5*2**i)
 raise RuntimeError('자동 복구 3회 실패. training.log 확인')
if __name__=='__main__':launch(sys.argv[1:])
