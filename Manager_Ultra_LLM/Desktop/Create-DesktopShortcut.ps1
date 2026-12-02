# Explicit user action only; no automatic installation or existing shortcut overwrite.
[CmdletBinding()]
param([string]$DestinationDirectory = [Environment]::GetFolderPath('DesktopDirectory'))
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$exe = Join-Path $PSScriptRoot 'NeuropolisManager.exe'
$icon = Join-Path $PSScriptRoot 'resources\app\neuropolis.ico'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf) -or -not (Test-Path -LiteralPath $icon -PathType Leaf)) {
    throw 'Распакуйте полный комплект Neuropolis Manager. EXE или иконка отсутствуют.'
}
if (-not $DestinationDirectory -or -not (Test-Path -LiteralPath $DestinationDirectory -PathType Container)) {
    throw 'Папка рабочего стола не найдена.'
}
# ProviderPath is the real filesystem path, not a PowerShell drive alias.
$desktop = (Resolve-Path -LiteralPath $DestinationDirectory).ProviderPath
$link = Join-Path $desktop 'Нейрополис Manager.lnk'
$target = (Resolve-Path -LiteralPath $exe).ProviderPath
$work = (Resolve-Path -LiteralPath $PSScriptRoot).ProviderPath
$iconPath = (Resolve-Path -LiteralPath $icon).ProviderPath
$stage = 'native ShellLink interop'
try {
    if (-not ('Neuropolis.ManagerDesktop.NativeShortcut' -as [type])) {
        # The Windows API is Unicode; no runtime installation or script-policy bypass.
        # IShellLinkW ABI: shobjidl_core.h, IPersistFile: objidl.h.
        Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

namespace Neuropolis.ManagerDesktop {
    [ComImport, Guid("000214F9-0000-0000-C000-000000000046"),
     InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    internal interface IShellLinkW {
        [PreserveSig] int GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int size, IntPtr findData, uint flags);
        [PreserveSig] int GetIDList(out IntPtr pidl);
        [PreserveSig] int SetIDList(IntPtr pidl);
        [PreserveSig] int GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder description, int size);
        [PreserveSig] int SetDescription([MarshalAs(UnmanagedType.LPWStr)] string description);
        [PreserveSig] int GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder directory, int size);
        [PreserveSig] int SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string directory);
        [PreserveSig] int GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder args, int size);
        [PreserveSig] int SetArguments([MarshalAs(UnmanagedType.LPWStr)] string args);
        [PreserveSig] int GetHotkey(out ushort hotkey);
        [PreserveSig] int SetHotkey(ushort hotkey);
        [PreserveSig] int GetShowCmd(out int show);
        [PreserveSig] int SetShowCmd(int show);
        [PreserveSig] int GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder path, int size, out int index);
        [PreserveSig] int SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string path, int index);
        [PreserveSig] int SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string path, uint reserved);
        [PreserveSig] int Resolve(IntPtr hwnd, uint flags);
        [PreserveSig] int SetPath([MarshalAs(UnmanagedType.LPWStr)] string path);
    }
    public sealed class LinkInfo {
        public string Target;
        public string WorkingDirectory;
        public string Arguments;
        public string Icon;
        public int IconIndex;
    }
    public static class NativeShortcut {
        [DllImport("shell32.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
        private static extern int SHParseDisplayName([MarshalAs(UnmanagedType.LPWStr)] string name,
            IntPtr bindContext, out IntPtr pidl, uint mask, out uint attributes);
        private const int InvalidArgument = unchecked((int)0x80070057);
        private static object NewLink() {
            return Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("00021401-0000-0000-C000-000000000046")));
        }
        private static void Check(int hr, string operation) {
            if (hr < 0) throw new COMException(operation + " failed (HRESULT 0x" + hr.ToString("X8") + ")", hr);
        }
        private static bool Same(string a, string b) {
            return String.Equals(a, b, StringComparison.OrdinalIgnoreCase);
        }
        public static LinkInfo Read(string file) {
            object obj = NewLink();
            try {
                // Load read-only. Never call Resolve, which may search or display UI.
                ((IPersistFile)obj).Load(file, 0);
                IShellLinkW link = (IShellLinkW)obj;
                StringBuilder target = new StringBuilder(260);
                StringBuilder work = new StringBuilder(32768);
                StringBuilder args = new StringBuilder(32768);
                StringBuilder icon = new StringBuilder(32768);
                int index;
                Check(link.GetPath(target, target.Capacity, IntPtr.Zero, 4), "IShellLinkW.GetPath");
                Check(link.GetWorkingDirectory(work, work.Capacity), "IShellLinkW.GetWorkingDirectory");
                Check(link.GetArguments(args, args.Capacity), "IShellLinkW.GetArguments");
                Check(link.GetIconLocation(icon, icon.Capacity, out index), "IShellLinkW.GetIconLocation");
                return new LinkInfo { Target=target.ToString(), WorkingDirectory=work.ToString(),
                    Arguments=args.ToString(), Icon=icon.ToString(), IconIndex=index };
            } finally { Marshal.FinalReleaseComObject(obj); }
        }
        public static bool Matches(LinkInfo link, string target, string work, string icon, int index, string args) {
            return Same(link.Target,target) && Same(link.WorkingDirectory,work) &&
                Same(link.Icon,icon) && link.IconIndex == index &&
                String.Equals(link.Arguments,args,StringComparison.Ordinal);
        }
        public static string CreateNew(string file, string target, string work, string icon, int index, string args, string description) {
            if (!File.Exists(target) || !Directory.Exists(work) || !File.Exists(icon))
                throw new IOException("Shortcut target, working directory or icon does not exist.");
            if (File.Exists(file) || Directory.Exists(file))
                throw new IOException("Shortcut destination already exists.");
            // Build and verify in the same directory, then move without replacement.
            string temp = Path.Combine(Path.GetDirectoryName(file), ".neuropolis-" + Guid.NewGuid().ToString("N") + ".lnk");
            string method = "IShellLinkW.SetPath";
            try {
                object obj = NewLink();
                try {
                    IShellLinkW link = (IShellLinkW)obj;
                    int hr = link.SetPath(target);
                    if (hr == InvalidArgument) {
                        // A verified existing filesystem object can also be represented by its
                        // Shell item ID list. Only retry this specific error, never a denied access.
                        IntPtr pidl = IntPtr.Zero;
                        uint attributes;
                        try {
                            Check(SHParseDisplayName(target, IntPtr.Zero, out pidl, 0, out attributes), "SHParseDisplayName after SetPath E_INVALIDARG");
                            if (pidl == IntPtr.Zero) throw new IOException("Shell item ID list is empty.");
                            Check(link.SetIDList(pidl), "IShellLinkW.SetIDList");
                            method = "IShellLinkW.SetIDList (SetPath E_INVALIDARG)";
                        } finally { if (pidl != IntPtr.Zero) Marshal.FreeCoTaskMem(pidl); }
                    } else { Check(hr, "IShellLinkW.SetPath"); }
                    Check(link.SetWorkingDirectory(work), "IShellLinkW.SetWorkingDirectory");
                    if (args.Length != 0) Check(link.SetArguments(args), "IShellLinkW.SetArguments");
                    Check(link.SetDescription(description), "IShellLinkW.SetDescription");
                    Check(link.SetIconLocation(icon,index), "IShellLinkW.SetIconLocation");
                    ((IPersistFile)obj).Save(temp,true);
                } finally { Marshal.FinalReleaseComObject(obj); }
                if (!Matches(Read(temp),target,work,icon,index,args))
                    throw new IOException("Native shortcut readback mismatch; no shortcut published.");
                // File.Move(source,destination) does not overwrite existing files.
                File.Move(temp,file);
                return method;
            } finally { if (File.Exists(temp)) File.Delete(temp); }
        }
    }
}
'@
    }
    if (Test-Path -LiteralPath $link) {
        $stage = 'existing shortcut readback'
        $item = Get-Item -LiteralPath $link -Force
        if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
        }
        try {
            $old = [Neuropolis.ManagerDesktop.NativeShortcut]::Read($link)
            $same = [Neuropolis.ManagerDesktop.NativeShortcut]::Matches($old,$target,$work,$iconPath,0,'')
        } catch { $same = $false }
        if (-not $same) {
            throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
        }
        Write-Output 'DESKTOP_SHORTCUT_ALREADY_VALID'
        return
    }
    $stage = 'native shortcut create and verified publication'
    $method = [Neuropolis.ManagerDesktop.NativeShortcut]::CreateNew($link,$target,$work,$iconPath,0,'','Нейрополис — локальное окно Manager')
    Write-Output ("DESKTOP_SHORTCUT_METHOD="+$method)
    Write-Output ("DESKTOP_SHORTCUT_CREATED="+$link)
} catch {
    $cause = $_.Exception.GetBaseException()
    $hr = '{0:X8}' -f $cause.HResult
    throw ("Shortcut stage '{0}' failed (PowerShell {1}; HRESULT 0x{2}): {3}" -f
        $stage,$PSVersionTable.PSVersion,$hr,$cause.Message)
}
