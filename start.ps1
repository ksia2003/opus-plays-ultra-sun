# Starts the emulator for play and broadcast: upper screen 960x576 at 0,0 and lower 320x240 at 960,0 of a 1280x720 picture, times K, window
# off the monitors, sound only to the virtual cable. With -Volume above 0 the sound is checked and the emulator is closed if it goes elsewhere.
param([string]$Rom, [string]$App="C:\Users\player\poke3ds\app", [int]$Volume=0, [int]$Limit=300, [string]$Vsync="false", [int]$Scale=4, [int]$Api=1, [string]$Stretch="true", [double]$Zoom=1.5)
$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"
$exe=(Get-ChildItem $App -Recurse -Filter azahar.exe | select -First 1).FullName; $ini=Join-Path (Split-Path $exe) "user\config\qt-config.ini"; $svcl="C:\Users\player\.herta-bb2\broadcast\svcl.exe"
Get-Process azahar -ErrorAction SilentlyContinue | ? { $_.Path -like "C:\Users\player\poke3ds\*" } | % { $_.Kill(); $_.WaitForExit(8000) | Out-Null }
$t=[IO.File]::ReadAllText($ini)
$set=[ordered]@{ layout_option=6; custom_top_x=0; custom_top_y=0; custom_top_width=[int](960*$Zoom); custom_top_height=[int](576*$Zoom); custom_bottom_x=[int](960*$Zoom); custom_bottom_y=0; custom_bottom_width=[int](320*$Zoom); custom_bottom_height=[int](240*$Zoom)
  resolution_factor=$Scale; frame_limit=$Limit; use_vsync=$Vsync; graphics_api=$Api; showStatusBar="false"; volume=($Volume/100); enable_audio_stretching=$Stretch; output_type=0; pauseWhenInBackground="false"; muteWhenInBackground="false" }
foreach($k in $set.Keys){ $v=$set[$k]
  if($t -notmatch "(?m)^$k="){ "setting not found: $k"; continue }
  $t=[regex]::Replace($t,"(?m)^$k\\default=.*$","$k\default=false"); $t=[regex]::Replace($t,"(?m)^$k=.*$","$k=$v") }
[IO.File]::WriteAllText($ini,$t)
Add-Type 'using System;using System.Text;using System.Runtime.InteropServices;public class W{public delegate bool E(IntPtr h,IntPtr l);[StructLayout(LayoutKind.Sequential)]public struct R{public int l,t,r,b;}
[DllImport("user32.dll")]public static extern bool SetWindowPos(IntPtr h,IntPtr a,int x,int y,int cx,int cy,uint f);[DllImport("user32.dll")]public static extern bool ShowWindowAsync(IntPtr h,int c);[DllImport("user32.dll")]public static extern bool GetClientRect(IntPtr h,out R r);
[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool EnumChildWindows(IntPtr h,E e,IntPtr l);[DllImport("user32.dll")]public static extern bool SetProcessDPIAware();
public static string Kids(IntPtr h){var s=new StringBuilder();EnumChildWindows(h,(c,l)=>{R r;GetClientRect(c,out r);s.Append(c+":"+r.r+"x"+r.b+" ");return true;},IntPtr.Zero);return s.ToString();}}'
[W]::SetProcessDPIAware()|Out-Null
# through WMI, so that the emulator outlives the SSH session
$id=(Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="`"$exe`" `"$Rom`""; CurrentDirectory=(Split-Path $exe); ProcessStartupInformation=(New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]7})}).ProcessId
$p=Get-Process -Id $id; for($i=0;$i -lt 60;$i++){ Start-Sleep -Milliseconds 250; $p.Refresh(); if($p.MainWindowHandle -ne 0){ break } }
$h=$p.MainWindowHandle; [W]::ShowWindowAsync($h,4)|Out-Null; [W]::SetWindowPos($h,[IntPtr]1,5000,3000,[int](1280*$Zoom+20),[int](720*$Zoom+100),0x4010)|Out-Null; Start-Sleep 3
[W]::SetWindowPos($h,[IntPtr]1,5000,3000,[int](1280*$Zoom+20),[int](720*$Zoom+100),0x4010)|Out-Null; $r=New-Object W+R; [W]::GetClientRect($h,[ref]$r)|Out-Null
"pid $id title '$($p.MainWindowTitle)' client $($r.r)x$($r.b) children $([W]::Kids($h))"
& $svcl /SetAppDefault "VB-Audio Virtual Cable\Device\CABLE Input\Render" all "$exe" | Out-Null; Start-Sleep 1
$csv="C:\Users\player\poke3ds\run\sound.csv"; Start-Process $svcl -ArgumentList '/scomma',$csv,'/Columns','"Name,Type,Direction,Device Name,Process ID,Process Path,Volume Percent"' -Wait -WindowStyle Hidden
$s=Get-Content $csv | ? { $_ -like "*$exe*" -and $_ -like "*,$id,*" }      # an emulator closed a moment ago still leaves its old sessions behind
"sound sessions:"; $s
if($Volume -gt 0 -and ($s | ? { $_ -notlike "*VB-Audio Virtual Cable*" })){ $p.Kill(); "closed: the sound was not on the virtual cable"; exit 1 }
