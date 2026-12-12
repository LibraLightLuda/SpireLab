using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
class Setup {
 [STAThread]
 public static int Main(string[] args){
  bool test=args.Length>0 && args[0]=="--test";
  string dest=test?Path.GetFullPath(args[1]):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"SpireLabStudio");
  try {
   if(!test && MessageBox.Show("SpireLab 0.3를 설치합니다.\n\n"+dest+"\n게임을 종료하세요. 공개 모델과 PyTorch 다운로드에 인터넷 연결이 필요합니다.\nSteam 게임 폴더에 모드 파일을 설치합니다. 설치 과정에서 세이브를 변경하지 않습니다.\nSpireLab만 켜면 일반 세이브를 사용합니다. 게임 내 삭제도 원본에 반영됩니다.","SpireLab",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 1;
   if(test && Directory.Exists(dest))throw new Exception("Use a new test directory");
   Directory.CreateDirectory(dest);
   using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("payload"))
   using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)){
    foreach(var file in zip.Entries){
     string path=Path.GetFullPath(Path.Combine(dest,file.FullName));
     if(!path.StartsWith(dest+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Bad archive");
     Directory.CreateDirectory(Path.GetDirectoryName(path));
     file.ExtractToFile(path,true);
    }
   }
   var start=new ProcessStartInfo(Path.Combine(dest,"cpython","python.exe"),"-I -X utf8 bootstrap.py"+(test?" --test":"")+(Array.IndexOf(args,"--cpu")>=0?" --cpu":""));
   start.WorkingDirectory=dest;start.UseShellExecute=false;
   using(var child=Process.Start(start)){child.WaitForExit();if(child.ExitCode!=0)throw new Exception("설치 검증 실패. 창에 표시된 오류를 확인하세요.");}
   if(!test)Process.Start("explorer.exe",dest);
   return 0;
  }catch(Exception e){Console.Error.WriteLine(e);if(!test)MessageBox.Show(e.Message,"SpireLab");return 1;}
 }
}
