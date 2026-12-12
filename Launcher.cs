using System;
using System.Diagnostics;
using System.IO;
class Launch{
 static void Main(){
 var dir=AppDomain.CurrentDomain.BaseDirectory;
 var start=new ProcessStartInfo(Path.Combine(dir,".venv","Scripts","pythonw.exe"),"studio.py");
 start.WorkingDirectory=dir;start.UseShellExecute=false;start.EnvironmentVariables["PYTHONUTF8"]="1";
 Process.Start(start);
 }
}
