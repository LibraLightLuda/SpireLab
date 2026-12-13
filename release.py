from pathlib import Path
import zipfile,subprocess,sys,os,json,hashlib
root=Path(__file__).resolve().parent
os.chdir(root)
files='core.py train.py tree.py strategy.py panel.py overlay.py studio.py resume.py cluster.py saves.py matchup.py bootstrap.py fetch.py weights.json SpireLab.cmd Overlay.cmd DisableMod.cmd install.ps1 mod/Bridge.cs mod/AdvicePanel.cs mod/AnalysisHost.cs mod/SaveRouting.cs mod/SpireLab.json mod/SpireLab.csproj build.ps1 Setup.cs release.py README_KO.md RESEARCH.md VERIFICATION.md'.split()
files+= ['mod/ActionMarks.cs','guides/overlay.html','guides/training.html','guides/guide.css','guides/card-priority.csv']
files+= ['advanced.py','selftest.py','SaveManager.cmd']
version=json.loads(Path('mod/SpireLab.json').read_text('utf-8-sig'))['version']
base=Path(sys.base_prefix)
def app(z):
 for f in files:z.write(f,f)
 z.write('SpireLab.exe')
 for f in ['LICENSE','NOTICE.md']:z.write('vendor/alpha/'+f,'third-party/AlphaDefect/'+f)
 for f in ['SpireLab.dll','SpireLab.json']:z.write('package/SpireLab/'+f)
 host=Path('vendor/alpha/game-v0.111.0/engine/Sts2Headless/bin/Release/net9.0')
 for f in ['Sts2Headless.dll','Sts2Headless.deps.json']:z.write(host/f)
 cfg=host/'Sts2Headless.runtimeconfig.json';data=json.loads(cfg.read_text('utf-8-sig'))
 for k in ['Sts2GameDir','Sts2Vocab','Sts2NoDownsideRelics']:data['runtimeOptions']['configProperties'][k]=''
 z.writestr(cfg.as_posix(),json.dumps(data))
def runtime(z):
 for path in base.rglob('*'):
  rel=path.relative_to(base)
  if rel.parts[0] not in ['DLLs','Lib','tcl','python.exe','pythonw.exe','python3.dll','python313.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt']:continue
  if any(k in rel.parts for k in ['__pycache__','site-packages','test','tests','idlelib','tkinter.test']) or path.is_dir() or path.suffix in ('.pyc','.pth'):continue
  z.write(path,'cpython/'+rel.as_posix())
 for p in Path('dn').rglob('*'):
  if p.is_file():z.write(p)
if __name__=='__main__':
 csc=Path(os.environ['windir'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
 subprocess.run([str(csc),'/nologo','/codepage:65001','/target:winexe','/platform:x64','/out:SpireLab.exe','Launcher.cs'],check=True)
 with zipfile.ZipFile('payload.zip','w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:app(z);runtime(z)
 with zipfile.ZipFile('payload.zip') as z:
  assert z.testzip()==None and not any(k.endswith(('sts2.dll','.save','.run','.pt','.model')) or k.startswith(('runtime/','runs/','saves/')) for k in z.namelist())
 dest=f'SpireLab-OneClick-{version}.exe'
 subprocess.run([str(csc),'/nologo','/codepage:65001','/target:winexe','/r:System.Drawing.dll','/platform:x64','/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Windows.Forms.dll','/resource:payload.zip,payload','/out:'+dest,'Setup.cs'],check=True)
 with zipfile.ZipFile(f'SpireLab-Source-{version}.zip','w',zipfile.ZIP_DEFLATED) as z:
  for f in files+['.gitignore','README.md','Launcher.cs','Setup.cmd','qa.py','stress.py','pathcheck/Probe.csproj','pathcheck/Program.cs','pathcheck/check.ps1','pathcheck/card-audit.py']:z.write(f)
  for f in ['LICENSE','NOTICE.md']:z.write('vendor/alpha/'+f,'third-party/AlphaDefect/'+f)
 print(dest,Path(dest).stat().st_size,hashlib.sha256(Path(dest).read_bytes()).hexdigest())

