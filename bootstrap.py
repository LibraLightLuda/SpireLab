"""Private runtime setup. The packaged launcher supplies CPython, .NET and compiled assemblies."""
from pathlib import Path
import os,sys,subprocess,json,zipfile,shutil,hashlib,re,winreg,urllib.request,time
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
os.environ['PYTHONUTF8']='1'
def execute(*args):subprocess.run(list(map(str,args)),check=True)
def game_dir():
 if os.environ.get('SPIRE_GAME'):return Path(os.environ['SPIRE_GAME'])
 with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:steam=Path(winreg.QueryValueEx(k,'SteamPath')[0])
 for d in [steam]+[Path(s.replace('\\\\','\\')) for s in re.findall(r'"path"\s+"([^"]+)"',(steam/'steamapps/libraryfolders.vdf').read_text('utf8'))]:
  p=d/'steamapps/common/Slay the Spire 2'
  if (p/'SlayTheSpire2.pck').is_file():return p
 raise RuntimeError('Steam 게임 폴더를 찾을 수 없습니다.')
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def setup(test,cpu):
 g=game_dir();src=g/'data_sts2_windows_x86_64'
 if sha(src/'sts2.dll')!='3fb1fa1bf0249087b706a5d0f062a60579e2f5b08df4ee477ddd6f2607f654d5':raise RuntimeError('v0.111.1 전용입니다.')
 print('1/5   Python과 PyTorch 환경을 설치합니다.',flush=True)
 exe=ROOT/'.venv/Scripts/python.exe'
 if not exe.exists():execute(sys.executable,'-m','venv','.venv')
 wheels='cpu' if cpu or not shutil.which('nvidia-smi') else 'cu128'
 execute(exe,'-m','pip','install','--disable-pip-version-check','torch==2.10.0','--index-url','https://download.pytorch.org/whl/'+wheels)
 execute(exe,'-m','pip','install','--disable-pip-version-check','numpy==2.5.5','psutil')
 print('2/5   AlphaDefect 원본과 버전을 확인합니다.',flush=True)
 pin='51b6ccba61d181740a040be0d76874a8f72ad544'
 file=ROOT/'alpha-pin.zip'
 if not file.exists():urllib.request.urlretrieve('https://codeload.github.com/hmty-CHEN/AlphaDefect-Public/zip/'+pin,file)
 if sha(file)!='ebcae396d58ebc7c9fe60a7c5fe0d58c134fa1eb7dc81a91b5cb2ec860fedb0a':
  file.unlink(missing_ok=True);raise RuntimeError('AlphaDefect archive SHA-256 mismatch')
 target=ROOT/'vendor/alpha'
 old=target/'game-v0.111.0';host=old/'engine/Sts2Headless/bin/Release/net9.0'
 with zipfile.ZipFile(file) as z:
  for key in z.namelist():
   name=key.partition('/')[2]
   if not name or key.endswith('/') or ':' in name or '..' in Path(name).parts:continue
   rel=name.removeprefix('game-v0.111.0/')
   if not rel.startswith(('engine/catalog/','engine/card_stats/','engine/game_version.txt','python/sts2rl/','python/sts2env/','tools/extract_pck.py','NOTICE.md','LICENSE')):continue
   path=target/name
   path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(z.read(key))
 print('3/5   사용자 소유 게임의 로컬 런타임을 구성합니다.',flush=True)
 rt=ROOT/'runtime';rt.mkdir(exist_ok=True)
 for f in list(src.glob('*.dll'))+[g/'release_info.json']:shutil.copyfile(f,rt/f.name)
 execute(exe,'-X','utf8','-I',target/'tools/extract_pck.py',g/'SlayTheSpire2.pck',rt/'res','localization/eng/','localization/zhs/','localization/kor/','localization/completion.json')
 cfg=host/'Sts2Headless.runtimeconfig.json'
 config=json.loads(cfg.read_text('utf-8-sig'))
 config['runtimeOptions']['configProperties'].update(Sts2GameDir=str(rt),Sts2Vocab=str(old/'engine/catalog/vocab.txt'),Sts2NoDownsideRelics=str(old/'engine/catalog/no_downside_relics.txt'))
 cfg.write_text(json.dumps(config),'utf8')
 print('4/5   공개 모델 5개를 설치하고 테스트합니다.',flush=True)
 execute(exe,'fetch.py')
 for c in ('DEFECT','IRONCLAD','NECROBINDER','SILENT','REGENT'):execute(exe,'train.py','verify','--workers','1','--char',c)
 if test:
  execute(exe,'studio.py','--check')
  print('Clean installation passed');return
 print('5/5   로컬 모드 설치',flush=True)
 execute('powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File','install.ps1','-Game',g)
 print('설치 완료. Steam에서 게임을 열고 SpireLab 모드를 켠 뒤 재시작하세요.',flush=True)
if __name__=='__main__':setup('--test' in sys.argv,'--cpu' in sys.argv)
