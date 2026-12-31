using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly:AssemblyTitle("MMD 工坊")]
[assembly:AssemblyProduct("MMD Atelier")]
[assembly:AssemblyDescription("MMD 镜头、动作与模型工作台")]
[assembly:AssemblyVersion("1.1.0.0")]
[assembly:AssemblyFileVersion("1.1.0.0")]

namespace MMDAtelier {
 internal sealed partial class Studio : Form {
    const string Origin="https://atelier.example/";
    static readonly string Root=Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory);
    static readonly Encoding Utf8=new UTF8Encoding(false);
    string data,cache,activeProject;
    readonly string[] inputs;
    readonly bool lightExample;
    readonly WebView2 web=new WebView2();
    readonly SemaphoreSlim queue=new SemaphoreSlim(1,1);
    readonly JavaScriptSerializer encoder=new JavaScriptSerializer{MaxJsonLength=67108864,RecursionLimit=90};
    Process py;
    bool closing;
    int writing=0;
    string running="";
    static readonly HashSet<string> changing=new HashSet<string>{"exportFit","exportTime","exportMaterial","exportTextures","exportMap","exportCheck","exportGrid","blink","lips","importSource","exportAudit","exportOverlay"};
    [DllImport("dwmapi.dll")]static extern int DwmSetWindowAttribute(IntPtr h,int name,ref int val,int size);
    [DllImport("user32.dll")]static extern bool SetProcessDpiAwarenessContext(IntPtr value);
    [STAThread] public static void Main(string[] argv){
        try{SetProcessDpiAwarenessContext((IntPtr)(-4));}catch{}
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
        Application.ThreadException+=(s,e)=>Fatal(e.Exception);
        try{Application.Run(new Studio(argv));}catch(Exception ex){Fatal(ex);}
    }
    static void Fatal(Exception exception){
#if QA
        File.AppendAllText(Path.Combine(Root,"qa-error.log"),exception.ToString()+Environment.NewLine,Utf8);
        Application.Exit();
#else
        MessageBox.Show("启动或运行出现问题。请完整解压程序文件，确认已安装 Microsoft Edge WebView2 运行时。\r\n\r\n"+exception.Message,"MMD 工坊",MessageBoxButtons.OK,MessageBoxIcon.Error);
#endif
    }
    public Studio(string[] argv){
        Text="MMD 工坊";StartPosition=FormStartPosition.CenterScreen;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        BackColor=Color.FromArgb(247,246,253);AutoScaleMode=AutoScaleMode.None;
        float d;using(Graphics g=Graphics.FromHwnd(IntPtr.Zero)){d=g.DpiX/96f;}
        Rectangle screen=Screen.PrimaryScreen.WorkingArea;
        MinimumSize=new Size((int)Math.Min(screen.Width*.8,720*d),(int)Math.Min(screen.Height*.8,530*d));
        ClientSize=new Size((int)Math.Min(screen.Width*.91,1536*d),(int)Math.Min(screen.Height*.855,988*d));
        if(ClientSize.Width/d<1240||ClientSize.Height/d<735)WindowState=FormWindowState.Maximized;
        data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MMDAtelier");
#if QA
        data=Environment.GetEnvironmentVariable("MMD_QA_DATA")??Path.Combine(Root,"qa-data");
        WindowState=FormWindowState.Normal;StartPosition=FormStartPosition.Manual;Location=new Point(0,0);
        ClientSize=new Size(1440,950);
#endif
        // A local, explicitly opened showcase gets a separate WebView profile.
        // This ensures that opening a sample never replaces the working draft.
        lightExample=argv.Contains("--example-light")&&argv.Any(f=>f.EndsWith(".mmda",StringComparison.OrdinalIgnoreCase)&&File.Exists(f));
#if !QA
        if(lightExample)data=Path.Combine(data,"LightExample");
#endif
        cache=Path.Combine(data,"preview","view-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(cache);
        inputs=argv.Where(f=>File.Exists(f)&&new[]{".mmda",".vmd",".pmx",".wav"}.Contains(Path.GetExtension(f).ToLowerInvariant())).Select(Path.GetFullPath).Take(128).ToArray();
        web.Dock=DockStyle.Fill;web.DefaultBackgroundColor=BackColor;Controls.Add(web);
        Shown+=async(s,e)=>{try{await InitializeWeb();}catch(Exception ex){Fatal(ex);Close();}};
        FormClosing+=OnClosing;FormClosed+=(s,e)=>Cleanup();
    }
#if QA
    protected override bool ShowWithoutActivation{get{return true;}}
#endif
    async Task InitializeWeb(){
        StartWorker();
        var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(data,"WebView"));
        await web.EnsureCoreWebView2Async(env);
        var core=web.CoreWebView2;var settings=core.Settings;
        settings.AreDefaultContextMenusEnabled=false;settings.AreDevToolsEnabled=false;
        settings.IsWebMessageEnabled=true;settings.IsStatusBarEnabled=false;
        settings.IsZoomControlEnabled=false;settings.IsPinchZoomEnabled=false;
        settings.AreBrowserAcceleratorKeysEnabled=false;settings.AreHostObjectsAllowed=false;
        settings.IsPasswordAutosaveEnabled=false;settings.IsGeneralAutofillEnabled=false;
        settings.IsSwipeNavigationEnabled=false;settings.IsBuiltInErrorPageEnabled=false;
        core.SetVirtualHostNameToFolderMapping("atelier.example",Path.Combine(Root,"ui"),CoreWebView2HostResourceAccessKind.DenyCors);
        core.SetVirtualHostNameToFolderMapping("preview.example",cache,CoreWebView2HostResourceAccessKind.Allow);
        core.NavigationStarting+=(s,e)=>{if(!e.Uri.StartsWith(Origin,StringComparison.Ordinal))e.Cancel=true;};
        core.NewWindowRequested+=(s,e)=>{e.Handled=true;};
        core.PermissionRequested+=(s,e)=>{e.State=CoreWebView2PermissionState.Deny;};
        core.DownloadStarting+=(s,e)=>{e.Cancel=true;};
        core.WebMessageReceived+=Message;
        core.NavigationCompleted+=async(s,e)=>{
            if(!e.IsSuccess){Fatal(new InvalidOperationException("界面资源读取失败 · "+e.WebErrorStatus));Close();return;}
#if QA
            try{
                await Task.Delay(110);
                string file=Environment.GetEnvironmentVariable("MMD_QA_SCRIPT")??Path.Combine(Root,"tests","qa.js");
                string ret=await web.ExecuteScriptAsync(File.ReadAllText(file,Utf8));
                File.WriteAllText(Path.Combine(data,"started.log"),ret,Utf8);
            }catch(Exception ex){Fatal(ex);}
#else
            await Task.CompletedTask;
#endif
        };
        core.Navigate(Origin+"index.html");
    }
    void StartWorker(){
        string exe=Path.Combine(Root,"runtime","python.exe");
        if(!File.Exists(exe)&&File.Exists(Path.Combine(Root,"build","compile.ps1")))
            exe=Path.Combine(Root,"build","runtime314","python.exe");
        if(!File.Exists(exe))throw new FileNotFoundException("缺少 runtime 运行文件，请检查解压结果");
        var info=new ProcessStartInfo(exe,"-B -I -u -X utf8 \""+Path.Combine(Root,"core","service.py")+"\"");
        info.WorkingDirectory=Root;info.UseShellExecute=false;info.CreateNoWindow=true;
        info.RedirectStandardInput=info.RedirectStandardOutput=info.RedirectStandardError=true;
        info.StandardOutputEncoding=Utf8;info.StandardErrorEncoding=Utf8;
        info.EnvironmentVariables["ATELIER_DATA"]=data;info.EnvironmentVariables["ATELIER_CACHE"]=cache;
        info.EnvironmentVariables["ATELIER_EXPORTS"]=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"MMD 工坊导出");
        info.EnvironmentVariables["OPENBLAS_NUM_THREADS"]="1";
#if QA
        info.EnvironmentVariables["ATELIER_EXPORTS"]=Path.Combine(data,"exports");
#endif
        py=new Process{StartInfo=info};
        py.ErrorDataReceived+=(s,e)=>{if(!String.IsNullOrEmpty(e.Data))try{
            string log=Path.Combine(data,"worker.log");
            if(File.Exists(log)&&new FileInfo(log).Length>2*1024*1024)File.WriteAllText(log,"",Utf8);
            File.AppendAllText(log,e.Data+Environment.NewLine,Utf8);
        }catch{}};
        py.Start();py.BeginErrorReadLine();
    }
    async Task<string> Compute(string op,string raw){
        if(changing.Contains(op))writing++;
        await queue.WaitAsync();
        try{
            if(closing)throw new OperationCanceledException();
            if(py==null||py.HasExited){StopWorker();StartWorker();}
            running=op;
            byte[] bytes=Utf8.GetBytes(raw.Replace("\n","").Replace("\r","")+"\n");
            var p=py;
            await p.StandardInput.BaseStream.WriteAsync(bytes,0,bytes.Length);
            await p.StandardInput.BaseStream.FlushAsync();
            string answer=await p.StandardOutput.ReadLineAsync();
            if(String.IsNullOrWhiteSpace(answer))throw new IOException("计算已停止，可重新执行。");
            return answer;
        }finally{
            running="";if(changing.Contains(op))writing--;
            queue.Release();
        }
    }
    static string Str(Dictionary<string,object> a,string key){
        object v;return a!=null&&a.TryGetValue(key,out v)&&v!=null?v.ToString():"";
    }
    void Reply(int id,string response){
        if(!closing&&!web.IsDisposed&&web.CoreWebView2!=null)web.CoreWebView2.PostWebMessageAsJson("{\"id\":"+id+",\"data\":"+response+"}");
    }
    async void Message(object sender,CoreWebView2WebMessageReceivedEventArgs e){
        if(!e.Source.StartsWith(Origin,StringComparison.Ordinal)||closing)return;
        int id=0;
        try{
            string raw=e.WebMessageAsJson;
            var req=encoder.Deserialize<Dictionary<string,object>>(raw);
            id=Convert.ToInt32(req["id"]);var op=Str(req,"op");
            var a=req.ContainsKey("args")?req["args"] as Dictionary<string,object>:null;
            if(op.StartsWith("native.")){
                string[] paths=op=="native.drop"?e.AdditionalObjects.OfType<CoreWebView2File>().Select(v=>v.Path).Take(128).ToArray():new string[0];
                await Task.Yield();
                object result=await Native(op.Substring(7),a,paths);
                Reply(id,encoder.Serialize(new{ok=true,result=result}));
            }else Reply(id,await Compute(op,raw));
        }catch(Exception ex){Reply(id,encoder.Serialize(new{ok=false,error=ex.Message}));}
    }
    void OnClosing(object sender,FormClosingEventArgs e){
        if(closing)return;
        if(writing>0&&e.CloseReason==CloseReason.UserClosing){
            e.Cancel=true;MessageBox.Show(this,"正在写入文件，请在当前文件完成后关闭窗口。","MMD 工坊",MessageBoxButtons.OK,MessageBoxIcon.Information);return;
        }
        closing=true;
    }
    void StopWorker(){
        if(py==null)return;
        try{if(!py.HasExited){py.StandardInput.Close();if(!py.WaitForExit(400))py.Kill();}}catch{}
        try{py.Dispose();}catch{}py=null;
    }
    void Cleanup(){
        StopWorker();web.Dispose();
        try{
            string home=Path.GetFullPath(Path.Combine(data,"preview"))+Path.DirectorySeparatorChar;
            if(Path.GetFullPath(cache).StartsWith(home+"view-",StringComparison.OrdinalIgnoreCase)&&Directory.Exists(cache)){
                foreach(var f in Directory.EnumerateFiles(cache))
                    if(new[]{".json",".bin",".png",".wav"}.Contains(Path.GetExtension(f)))File.Delete(f);
                Directory.Delete(cache,false);
            }
        }catch{}
    }
 }
}
