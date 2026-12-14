using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;
using System.Windows.Forms;
class Launcher {
 static string root=AppDomain.CurrentDomain.BaseDirectory;
 static string demo=Path.Combine(root,"demo");
 static string errors="",url="http://127.0.0.1:8765/";
 static void Try(string name,Action action){
  try{action();}catch(Exception e){errors+=name+" - "+e.Message+"\n";}
 }
 static void Start(string file,string args,string dir){
  var info=new ProcessStartInfo(file,args){WorkingDirectory=dir,UseShellExecute=false,CreateNoWindow=true};
  info.EnvironmentVariables["RV16_NO_BROWSER"]="1";
  var p=Process.Start(info);
  if(p.WaitForExit(600)&&p.ExitCode!=0) throw new Exception("Exited with code "+p.ExitCode);
 }
 static bool Ready(){
  try{
   var r=WebRequest.Create(url); r.Proxy=null;r.Timeout=650;
   using(var response=r.GetResponse())
   using(var reader=new StreamReader(response.GetResponseStream()))
    return reader.ReadToEnd().Contains("RV16-Pipe Workbench");
  }catch{return false;}
 }
 static bool Open(string process,string title){
  foreach(var p in Process.GetProcessesByName(process))
   if(p.MainWindowTitle.IndexOf(title,StringComparison.OrdinalIgnoreCase)>=0)return true;
  return false;
 }
 [STAThread] static void Main(){
  bool first;
  using(var mutex=new Mutex(true,"Local\\RV16PipeLaunch",out first)){
   if(!first)return;
   if(!Directory.Exists(demo)){MessageBox.Show("Keep Start-RV16.exe inside the RV16-Pipe project folder.");return;}
   Try("Workbench server",delegate{
    if(Ready())return;
    string python=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),@"Programs\Python\Python312\python.exe");
    Start(File.Exists(python)?python:"python.exe",@"ui\launch_ui.py",root);
   });
   Try("CPU Sim",delegate{
    if(!Open("javaw","RV16")&&!Open("java","RV16"))
     Start(Path.Combine(root,@".demo-runtime\java\bin\javaw.exe"),@"-jar ..\.demo-runtime\cpu\CPUSim-4.0.11.jar -m RV16.cpu -t common.a",demo);
   });
   Try("Logisim",delegate{
    if(!Open("logisim-evolution","Live"))
     Start(@"C:\Program Files\logisim-evolution\logisim-evolution.exe","\""+Path.Combine(demo,"Live.circ")+"\"",demo);
   });
   Try("Workbench",delegate{
    for(int i=0;i<30;i++){
     if(Ready()){Process.Start(url);return;}Thread.Sleep(350);
    }
    throw new Exception("Server unavailable on port 8765. Check Python and the UI dependencies.");
   });
   Try("PowerPoint",delegate{
    string ppt=Path.Combine(root,@"submission\RV16-Pipe.pptx");
    if(!File.Exists(ppt))throw new FileNotFoundException(ppt);
    Process.Start(ppt);
   });
   if(errors!="")MessageBox.Show(errors,"RV16-Pipe launch issues");
  }
 }
}
