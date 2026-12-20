param([string]$Build,[string]$Case,[string]$Name,[string]$Action='quit')
$ErrorActionPreference='Stop'
$t=Split-Path -Parent $PSScriptRoot
$dist=Join-Path $t "$Build/NeuropolisManager-win-x64"
$env:NEUROPOLIS_DEV_PROFILE=Join-Path $t "$Case/profile"
New-Item -ItemType Directory -Path $env:NEUROPOLIS_DEV_PROFILE | Out-Null
$p=Start-Process -FilePath "$dist/NeuropolisManager.exe" -WorkingDirectory $dist -PassThru
$timer=[Diagnostics.Stopwatch]::StartNew()
do{Start-Sleep -Milliseconds 100
$p.Refresh()
if($timer.ElapsedMilliseconds -gt 30000 -or $p.HasExited){throw "No window"}
}until($p.MainWindowHandle -ne 0)
if($p.Path -ne "$dist\NeuropolisManager.exe"){throw 'Not a task process'}
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
using System.Collections.Generic;
public class TrayInspect {
[DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg,int w,int l);
[DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out int id);
[DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, [Out] int[] r);
[DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h,IntPtr dc,uint f);
[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
[DllImport("user32.dll")] public static extern int GetClassName(IntPtr h,StringBuilder name,int len);
public delegate bool EnumProc(IntPtr h,IntPtr p);
[DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb,IntPtr p);
public static IntPtr[] List(int pid){
    var output=new List<IntPtr>();
    EnumWindows((h,p)=>{int i; GetWindowThreadProcessId(h,out i); if(i==pid )output.Add(h); return true;},IntPtr.Zero);
    return output.ToArray();
}
public static string ClassName(IntPtr h){
    var s=new StringBuilder(240); GetClassName(h,s,s.Capacity);return s.ToString();
}
public static void Send(IntPtr h,int id,uint msg,int w,int l){
    int i; GetWindowThreadProcessId(h,out i); if(i!=id||!PostMessage(h,msg,w,l))throw new Exception("Lost ownership");
}
}
'@
function Save-WindowPixels([IntPtr]$H,[string]$File){
  $r=[int[]]::new(4)
  if(-not [TrayInspect]::GetWindowRect($H,$r)){throw 'Invalid rectangle'}
  $img=[System.Drawing.Bitmap]::new($r[2]-$r[0],$r[3]-$r[1])
  $g=[System.Drawing.Graphics]::FromImage($img)
  $dc=$g.GetHdc()
  $ok=[TrayInspect]::PrintWindow($H,$dc,2)
  $g.ReleaseHdc($dc)
  $g.Dispose()
  if($ok){$img.Save($File,[Drawing.Imaging.ImageFormat]::Png)}
  $img.Dispose()
}
$hostId=[IntPtr]([TrayInspect]::List($p.Id) | Where-Object {[TrayInspect]::ClassName($_) -eq 'Electron_NotifyIconHostWindow'} |Select-Object -First 1)
$mainId=$p.MainWindowHandle
Start-Sleep -Seconds 1
@{initial_pid=$p.Id;start=@{host=$hostId.ToInt64();hwnd=$mainId.ToInt64()}}|ConvertTo-Json|Set-Content "$t/$Case/tray-results.json"
foreach($actionName in 'hide','open','quit'){
  [TrayInspect]::Send($hostId,$p.Id,32769,3,516)
  Start-Sleep -Milliseconds 350
  $h=[TrayInspect]::GetForegroundWindow()
  if($h -notin [TrayInspect]::List($p.Id) -or $h -eq $mainId){throw 'Popup not ours'}
  $keys=switch($actionName){
    'hide'{@(36,40)}
    'open'{@(36)}
    'quit'{@(35)}
  }
  $n=0
  foreach($k in $keys){
    [TrayInspect]::Send($h,$p.Id,256,$k,1)
    Start-Sleep -Milliseconds 180
    Save-WindowPixels $h "$t/$Case/$actionName-$n.png"
    $n++
  }
  [TrayInspect]::Send($h,$p.Id,256,13,1)
  Start-Sleep -Milliseconds 450
  Write-Output "$actionName visible=$([TrayInspect]::IsWindowVisible($mainId))"
}
Write-Output "exit=$($p.WaitForExit(3000))"
