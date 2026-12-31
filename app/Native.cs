using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Text;
using Microsoft.Web.WebView2.Core;

namespace MMDAtelier {
 internal sealed partial class Studio : Form {
    [DllImport("dwmapi.dll")]
    private static extern int DwmGetColorizationColor(out uint color, out bool opaque);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]
    private static extern bool SystemParametersInfo(uint action, uint size, StringBuilder path, uint flags);
    [StructLayout(LayoutKind.Sequential)]
    struct MemoryStatus {
        public uint Length, Load;
        public ulong Total, Free, TotalPage, FreePage, TotalVirtual, FreeVirtual, Extra;
    }
    [DllImport("kernel32.dll")]
    private static extern bool GlobalMemoryStatusEx(ref MemoryStatus mem);
    object EnvironmentInfo(){
        MemoryStatus mem=new MemoryStatus();mem.Length=(uint)Marshal.SizeOf(typeof(MemoryStatus));
        GlobalMemoryStatusEx(ref mem);
        return new {example=lightExample,cores=Environment.ProcessorCount,ram=(long)(mem.Total>>20),free=(long)(mem.Free>>20),
                    contrast=SystemInformation.HighContrast};
    }
    string SystemAccent(){
        uint color;
        bool opaque;
        try{
            object value=Microsoft.Win32.Registry.GetValue(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\DWM","AccentColor",null);
            if(value is int){
                color=unchecked((uint)(int)value);
                return String.Format("#{0:x2}{1:x2}{2:x2}",color&255,(color>>8)&255,(color>>16)&255);
            }
            if(DwmGetColorizationColor(out color,out opaque)==0)return "#"+(color&0xffffff).ToString("x6");
        }catch{}
        Color c=SystemColors.Highlight;
        return String.Format("#{0:x2}{1:x2}{2:x2}",c.R,c.G,c.B);
    }
    object LocalWallpaper(){
        // Only called on an explicit choice of wallpaper as the color source.
        var path=new StringBuilder(1024);
        SystemParametersInfo(0x0073,(uint)path.Capacity,path,0);
        string current=path.ToString();
        string cached=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),"Microsoft","Windows","Themes","TranscodedWallpaper");
        foreach(var candidate in new[]{cached,current}){
            try{
                if(!String.IsNullOrWhiteSpace(candidate)&&!candidate.StartsWith(@"\\")&&Path.IsPathRooted(candidate)&&
                   new DriveInfo(Path.GetPathRoot(candidate)).DriveType!=DriveType.Network&&File.Exists(candidate)){
                    var info=new FileInfo(candidate);
                    return new{path=candidate,stamp=info.LastWriteTimeUtc.Ticks.ToString()+"-"+info.Length};
                }
            }catch{}
        }
        throw new IOException("无法读取本机壁纸，可改用系统主题色或自选图片。");
    }
    string ReadProject(string file){
        if(!File.Exists(file)||!String.Equals(Path.GetExtension(file),".mmda",StringComparison.OrdinalIgnoreCase))throw new IOException("项目格式应为 .mmda");
        if(new FileInfo(file).Length>12*1024*1024)throw new IOException("项目文件过大");
        string content=File.ReadAllText(file,Utf8);
        activeProject=Path.GetFullPath(file);return content;
    }
    object SaveProject(Dictionary<string,object> args){
        string path=activeProject;
        if(String.IsNullOrEmpty(path)||Str(args,"saveAs")=="True"){
            using(var dlg=new SaveFileDialog()){
                dlg.Title="保存工坊项目";dlg.Filter="工坊项目 (*.mmda)|*.mmda";
                dlg.AddExtension=true;dlg.DefaultExt="mmda";dlg.OverwritePrompt=true;
                dlg.FileName=Str(args,"name")+".mmda";dlg.RestoreDirectory=true;
                if(dlg.ShowDialog(this)!=DialogResult.OK)return null;
                path=dlg.FileName;
            }
        }
        if(!String.Equals(Path.GetExtension(path),".mmda",StringComparison.OrdinalIgnoreCase))throw new IOException("请使用 .mmda 扩展名");
        string value=Str(args,"content");
        if(Utf8.GetByteCount(value)>12*1024*1024)throw new IOException("项目文件过大，请减少模型数量");
        string temp=path+"."+Guid.NewGuid().ToString("N")+".tmp";
        try{
            File.WriteAllText(temp,value,Utf8);
            if(File.Exists(path))File.Replace(temp,path,null);else File.Move(temp,path);
        }finally{if(File.Exists(temp))File.Delete(temp);}
        activeProject=path;
        return path;
    }
    string[] OpenFiles(Dictionary<string,object> a) {
        using(var d=new OpenFileDialog()){
            d.RestoreDirectory=true;d.Multiselect=Str(a,"multi")=="True";
            d.Title=Str(a,"title");
            switch(Str(a,"type")){
                case "image":d.Filter="取色图片|*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tga;*.tif;*.tiff;*.gif;*.jfif";break;
                case "pmx":d.Filter="PMX 模型|*.pmx";break;
                case "vmd":d.Filter="VMD 动作与镜头|*.vmd";break;
                case "wav":d.Filter="PCM WAV|*.wav";break;
                case "ref":d.Filter="参考模型或 ZIP|*.pmx;*.zip";break;
                case "project":d.Filter="工坊项目|*.mmda";break;
                case "csv":d.Filter="材质词典或对照表|*.csv";break;
                default:d.Filter="工坊素材|*.pmx;*.vmd;*.wav;*.mmda|PMX 模型|*.pmx|VMD 动作与镜头|*.vmd|WAV|*.wav|工坊项目|*.mmda";break;
            }
            if(Directory.Exists(Str(a,"dir")))d.InitialDirectory=Str(a,"dir");
            return d.ShowDialog(this)==DialogResult.OK?d.FileNames:new string[0];
        }
    }
    async Task<object> Native(string op,Dictionary<string,object> a,string[] paths){
        await Task.CompletedTask;
        string file=Str(a,"path");
        switch(op){
            case "environment":return EnvironmentInfo();
            case "accent":return SystemAccent();
            case "wallpaper":return LocalWallpaper();
            case "inputs":return inputs;
            case "manual":
                string guide=Path.Combine(Root,"使用说明.html");
                if(!File.Exists(guide))guide=Path.Combine(Root,"docs","使用说明.html");
                if(!File.Exists(guide))throw new FileNotFoundException("请确认已解压使用说明。");
                Process.Start(new ProcessStartInfo(guide){UseShellExecute=true});return true;
            case "open":return OpenFiles(a);
            case "drop":return paths;
            case "folder":return FolderPicker.Show(Handle,file,Str(a,"title"));
            case "explore":
                if(String.IsNullOrEmpty(file)||!Directory.Exists(file))throw new DirectoryNotFoundException("所在文件夹已移动或尚未建立");
                Process.Start("explorer.exe","\""+Path.GetFullPath(file)+"\"");return true;
            case "read":return ReadProject(file);
            case "save":return SaveProject(a);
            case "detach":activeProject=null;return true;
            case "theme":
                int dark=Str(a,"dark")=="True"?1:0;
                try{DwmSetWindowAttribute(Handle,20,ref dark,4);}catch{}
                return true;
            case "caption":
                string n=Str(a,"name").Replace("\n"," ").Replace("\r"," ");
                Text=(n.Length>0?n.Substring(0,Math.Min(n.Length,90))+"   ·   ":"")+"MMD 工坊";return true;
            case "zoom":
                double z=Convert.ToDouble(a["value"]);
                web.ZoomFactor=Math.Max(.65,Math.Min(2,z));return web.ZoomFactor;
            case "cancel":
                if(!String.IsNullOrEmpty(running)&&!changing.Contains(running)&&py!=null&&!py.HasExited){py.Kill();return true;}
                return false;
            case "search":
                string q=Str(a,"name");if(q.Length>128)q=q.Substring(0,128);
                Process.Start(new ProcessStartInfo("https://www.bing.com/search?q="+Uri.EscapeDataString("MMD "+q+" モデル配布 PMX")){UseShellExecute=true});return true;
#if QA
            case "qaShot":
                using(var stream=File.Create(Path.Combine(data,Str(a,"name")+".png"))){await web.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream);}
                return true;
            case "qaSize":
                ClientSize=new Size(Convert.ToInt32(a["w"]),Convert.ToInt32(a["h"]));return true;
            case "qaLog":
                File.AppendAllText(Path.Combine(data,"qa.jsonl"),encoder.Serialize(a)+"\n",Utf8);return true;
            case "qaExit":
                BeginInvoke((Action)(()=>Close()));return true;
            case "qaRead":return File.ReadAllText(Path.Combine(data,"fixtures.json"),Utf8);
#endif
            default:throw new InvalidOperationException("未知系统命令");
        }
    }
 }
}
