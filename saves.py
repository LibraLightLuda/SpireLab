"""Copy-only save management. Never link or write to vanilla slots."""
from pathlib import Path
import os,json,datetime,shutil,hashlib,uuid,ctypes,sys,subprocess
import psutil
def documents():
 buf=ctypes.create_unicode_buffer(32768)
 if ctypes.windll.shell32.SHGetFolderPathW(None,5,None,0,buf)!=0:raise RuntimeError('문서 폴더 확인 실패')
 return Path(buf.value)/'SpireLab Backups'
root=Path(os.environ['APPDATA'])/'SlayTheSpire2'/'steam'
def stopped():
 if any((p.info['name'] or '').lower()=='slaythespire2.exe' for p in psutil.process_iter(['name'])):raise RuntimeError('게임을 먼저 종료하세요.')
def hashes(tree):
 result={}
 if tree.is_symlink() or tree.is_junction():raise ValueError('연결된 폴더는 사용할 수 없습니다.')
 for p in tree.rglob('*'):
  if p.is_symlink() or p.is_junction():raise ValueError('링크 발견')
  if p.is_file():
   with open(p,'rb') as stream:result[p.relative_to(tree).as_posix()]=hashlib.file_digest(stream,'sha256').hexdigest()
 return result
def backup():
 stopped();dst=documents()/(datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
 a=hashes(root)
 if not a:raise ValueError('Steam 저장 데이터 없음')
 shutil.copytree(root,dst/'steam')
 if hashes(dst/'steam')!=a or hashes(root)!=a:raise RuntimeError('데이터가 변경되어 중단했습니다.')
 (dst/'hashes.json').write_text(json.dumps(a,indent=2),'utf8')
 return dst
def copy_slot(account,src,dst,archive=None):
 stopped()
 if src not in (1,2,3) or dst not in (1,2,3) or not account.isdecimal():raise ValueError('슬롯 번호 오류')
 live=root/account
 if live.is_symlink() or live.is_junction() or not live.is_dir():raise ValueError('계정 오류')
 source=live/f'profile{src}'
 if archive:
  if Path(archive).name!=archive or archive.startswith('.'):raise ValueError('백업 오류')
  folder=documents()/archive
  expected=json.loads((folder/'hashes.json').read_text('utf-8-sig'))
  if isinstance(expected,list):expected={e['path'].replace(chr(92),'/'):e['sha'].lower() for e in expected}
  if hashes(folder/'steam')!=expected:raise ValueError('백업 무결성 확인 실패')
  source=folder/'steam'/account/f'profile{src}'
 target=live/'modded'/f'profile{dst}'
 if target.parent.is_junction() or target.parent.is_symlink():raise ValueError('연결된 경로')
 if target.exists() and hashes(target):raise ValueError('대상 슬롯에 기록이 있습니다. 빈 슬롯을 선택하세요.')
 for name in ['progress.save','current_run.save']:
  p=source/'saves'/name
  if p.exists() or name=='progress.save':json.loads(p.read_text('utf-8-sig'))
 before=hashes(source);bk=backup();tmp=live/('.spirelab-copy-'+uuid.uuid4().hex)
 shutil.copytree(source,tmp)
 if hashes(tmp)!=before or hashes(source)!=before:raise RuntimeError('원본 변경')
 stopped()
 target.parent.mkdir(exist_ok=True)
 if target.exists():
  if hashes(target):raise RuntimeError('대상이 변경되었습니다.')
  empty=live/('.spirelab-empty-'+uuid.uuid4().hex)
  target.rename(empty)
 try:tmp.rename(target)
 except Exception:
  if 'empty' in locals() and empty.exists() and not target.exists():empty.rename(target)
  raise
 if 'empty' in locals() and not hashes(empty):
  for p in sorted(empty.rglob('*'),key=lambda x:-len(x.parts)):p.rmdir()
  empty.rmdir()
 if hashes(target)!=before or hashes(source)!=before:raise RuntimeError('복사 확인 실패')
 return f'모드 프로필 {dst}번에 {len(before)}개 파일 복사 및 확인 완료. 백업 {bk}'
def ui():
 import tkinter as tk
 from tkinter import ttk,messagebox
 win=tk.Tk();win.title('SpireLab  /  세이브 보호');win.geometry('620x435')
 acc=[p for p in root.iterdir() if p.is_dir() and p.name.isdigit()]
 acc.sort(key=lambda p:(p/'settings.save').stat().st_mtime if (p/'settings.save').exists() else 0,reverse=True)
 def text(s):ttk.Label(win,text=s).pack(anchor='w',padx=20,pady=6)
 text('SpireLab 단독 사용 시 일반 기록이 열립니다. 다른 모드용 사본은 선택 사항입니다.')
 def choose(vals):
  box=ttk.Combobox(win,state='readonly',width=63,values=vals);box.current(0);box.pack(padx=20,pady=4);return box
 who=choose(['Steam  ••••'+p.name[-4:] for p in acc])
 summary=ttk.Label(win);summary.pack(anchor='w',padx=20,pady=8)
 def refresh(*_):
  a=acc[who.current()]
  def show(p):
   return '비어 있음' if not hashes(p) else f"{len(list(p.rglob('*.run')))}판"+(' · 진행 중' if (p/'saves/current_run.save').exists() else '')
  summary.config(text='\n'.join(f'{i}번     일반  {show(a/f"profile{i}")}          모드  {show(a/"modded"/f"profile{i}")}' for i in (1,2,3)))
 who.bind('<<ComboboxSelected>>',refresh);refresh()
 archives=['현재 일반 프로필']+sorted([x.parent.name for x in documents().glob('*/hashes.json')],reverse=True)
 ar=choose(archives);src=choose([f'원본 일반 {i}번' for i in range(1,4)]);dst=choose([f'대상 모드 {i}번' for i in range(1,4)])
 def do(fn):
  try:messagebox.showinfo('세이브',str(fn()));refresh()
  except Exception as e:messagebox.showerror('작업 중단',str(e))
 ttk.Button(win,text='전체 백업 및 무결성 확인',command=lambda:do(backup)).pack(pady=5)
 ttk.Button(win,text='백업 후 빈 모드 슬롯에 복사',command=lambda:do(lambda:copy_slot(acc[who.current()].name,src.current()+1,dst.current()+1,ar.get() if ar.current() else None))).pack(pady=5)
 ttk.Button(win,text='백업 폴더 열기',command=lambda:os.startfile(documents())).pack()
 win.mainloop()
if __name__=='__main__':ui()
