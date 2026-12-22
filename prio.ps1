# prio.ps1 : the game, OBS and our own helpers are served before everything else on this PC (WSL included)
Get-Process azahar,obs64 -ErrorAction SilentlyContinue | % { try { $_.PriorityClass='High' } catch { "$($_.ProcessName): $($_.Exception.Message)" } }
Get-CimInstance Win32_Process | ? { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'poke3ds\\(t\\host|music\\play)\.py' } | % { try { (Get-Process -Id $_.ProcessId).PriorityClass='High' } catch { $_.Exception.Message } }
Get-Process obs-browser-page,audiodg -ErrorAction SilentlyContinue | % { try { $_.PriorityClass='AboveNormal' } catch {} }
Get-Process azahar,obs64,python -ErrorAction SilentlyContinue | % { "$($_.ProcessName) $($_.Id) $($_.PriorityClass)" }
# the game's window keeps its size and stays off the screens; the picture on air and the tools depend on both
Add-Type 'using System;using System.Runtime.InteropServices;public class Q{[StructLayout(LayoutKind.Sequential)]public struct R{public int l,t,r,b;}[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);[DllImport("user32.dll")]public static extern bool SetWindowPos(IntPtr h,IntPtr a,int x,int y,int cx,int cy,uint f);[DllImport("user32.dll")]public static extern bool SetProcessDPIAware();[DllImport("user32.dll")]public static extern bool IsIconic(IntPtr h);[DllImport("user32.dll")]public static extern bool IsZoomed(IntPtr h);[DllImport("user32.dll")]public static extern bool ShowWindowAsync(IntPtr h,int c);}'
[Q]::SetProcessDPIAware() | Out-Null
Get-Process azahar -ErrorAction SilentlyContinue | ? { $_.MainWindowHandle -ne 0 } | % { $h=$_.MainWindowHandle; $r=New-Object Q+R; [Q]::GetWindowRect($h,[ref]$r) | Out-Null
  if([Q]::IsIconic($h) -or [Q]::IsZoomed($h)){ [Q]::ShowWindowAsync($h,4) | Out-Null; Start-Sleep -Milliseconds 300 }
  if($r.l -ne 5000 -or $r.t -ne 3000 -or ($r.r-$r.l) -ne 1940 -or ($r.b-$r.t) -ne 1180){ [Q]::SetWindowPos($h,[IntPtr]1,5000,3000,1940,1180,0x4010) | Out-Null; "window put back (was $($r.l),$($r.t) $($r.r-$r.l)x$($r.b-$r.t))" } }
