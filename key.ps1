# key.ps1 vk [times] : posts a key to the emulator's window without giving it focus
param([int]$Vk,[int]$Times=1)
Add-Type 'using System;using System.Runtime.InteropServices;public class K{[DllImport("user32.dll")]public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);[DllImport("user32.dll")]public static extern uint MapVirtualKey(uint c,uint t);}'
$h=(Get-Process azahar | ? { $_.Path -like "C:\Users\player\poke3ds\*" } | select -First 1).MainWindowHandle; $s=[K]::MapVirtualKey($Vk,0)
for($i=0;$i -lt $Times;$i++){ [K]::PostMessage($h,0x100,[IntPtr]$Vk,[IntPtr](1 -bor ($s -shl 16)))|Out-Null; Start-Sleep -Milliseconds 12; [K]::PostMessage($h,0x101,[IntPtr]$Vk,[IntPtr](0xC0000001 -bor ($s -shl 16)))|Out-Null; Start-Sleep -Milliseconds 12 }
"posted $Vk x$Times to $h"
