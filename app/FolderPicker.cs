using System;
using System.IO;
using System.Runtime.InteropServices;

namespace MMDAtelier {
    internal static class FolderPicker {
        [ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")]
        private class FileDialog { }
        [ComImport, Guid("42F85136-DB7E-439C-85F1-E4075D135FC8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IFileDialog {
            [PreserveSig] int Show(IntPtr owner);
            void SetFileTypes(uint n, IntPtr specs);
            void SetFileTypeIndex(uint i);
            void GetFileTypeIndex(out uint i);
            void Advise(IntPtr events, out uint cookie);
            void Unadvise(uint cookie);
            void SetOptions(uint options);
            void GetOptions(out uint options);
            void SetDefaultFolder(IShellItem folder);
            void SetFolder(IShellItem folder);
            void GetFolder(out IShellItem folder);
            void GetCurrentSelection(out IShellItem item);
            void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string name);
            void GetFileName([MarshalAs(UnmanagedType.LPWStr)] out string name);
            void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string title);
            void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
            void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string text);
            void GetResult(out IShellItem item);
        }
        [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IShellItem {
            void BindToHandler(IntPtr context,ref Guid h,ref Guid riid,out IntPtr o);
            void GetParent(out IShellItem item);
            void GetDisplayName(uint n, [MarshalAs(UnmanagedType.LPWStr)] out string path);
            void GetAttributes(uint flags, out uint result);
            void Compare(IShellItem other,uint hint,out int result);
        }
        [DllImport("shell32.dll",CharSet=CharSet.Unicode,PreserveSig=true)]
        private static extern int SHCreateItemFromParsingName(string path,IntPtr ctx,ref Guid id,out IShellItem item);

        public static string Show(IntPtr owner, string path, string title) {
            IFileDialog dlg=(IFileDialog)new FileDialog();
            IShellItem initial=null,chosen=null;
            try {
                uint options;
                dlg.GetOptions(out options);
                dlg.SetOptions(options|0x20|0x40|0x800|0x8|0x2000000);
                dlg.SetTitle(title);
                dlg.SetOkButtonLabel("选择文件夹");
                Guid id=typeof(IShellItem).GUID;
                if(Directory.Exists(path)&&SHCreateItemFromParsingName(path,IntPtr.Zero,ref id,out initial)==0)dlg.SetFolder(initial);
                if(dlg.Show(owner)!=0)return "";
                dlg.GetResult(out chosen);
                string result;
                chosen.GetDisplayName(0x80058000,out result);
                return result;
            }finally{
                if(initial!=null)Marshal.ReleaseComObject(initial);
                if(chosen!=null)Marshal.ReleaseComObject(chosen);
                Marshal.ReleaseComObject(dlg);
            }
        }
    }
}
