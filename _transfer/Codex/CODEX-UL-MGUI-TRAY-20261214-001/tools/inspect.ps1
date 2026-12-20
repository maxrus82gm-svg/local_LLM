param([string]$Build,[string]$Case,[string]$Name,[string]$Action='quit')
$ErrorActionPreference='Stop'
$t=Split-Path -Parent $PSScriptRoot
$dist=Join-Path $t "$Build/NeuropolisManager-win-x64"
$data=Get-Content -Raw -LiteralPath "$t/$Case/tray-results.json" | ConvertFrom-Json
$p=Get-Process -Id $data.initial_pid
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
    EnumWindows((h,p)=>{int i; GetWindowThreadProcessId(h,out i); if(i==pid && IsWindowVisible(h))output.Add(h); return true;},IntPtr.Zero);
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
$hostId=[IntPtr]$data.start.host
$mainId=[IntPtr]$data.start.hwnd
foreach($h in [TrayInspect]::List($p.Id)){
  Write-Output "start $h $([TrayInspect]::ClassName($h))"
  if($h -ne $mainId){[TrayInspect]::Send($h,$p.Id,256,27,1)}
}
Start-Sleep -Milliseconds 250
[TrayInspect]::Send($hostId,$p.Id,32769,3,516)
Start-Sleep -Milliseconds 400
foreach($h in [TrayInspect]::List($p.Id)){
  $cls=[TrayInspect]::ClassName($h)
  Write-Output "popup $h $cls foreground=$([TrayInspect]::GetForegroundWindow() -eq $h)"
  if($h -eq $mainId -or $cls -notlike 'Chrome_WidgetWin*'){continue}
  Save-WindowPixels $h "$t/$Case/$Name-$h.png"
  $key=if($Action -eq 'quit'){35}else{36}
  [TrayInspect]::Send($h,$p.Id,256,$key,1)
  Start-Sleep -Milliseconds 180
  Save-WindowPixels $h "$t/$Case/$Name-$h-key.png"
  [TrayInspect]::Send($h,$p.Id,256,13,1)
}
Write-Output "exit=$($p.WaitForExit(3000))"
