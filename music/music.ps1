# music.ps1 [folder] [volume] : (re)starts the true-speed music player on its own
param([string]$Dir="C:\Users\player\poke3ds\music\sun",[string]$Vol="0.6")
$py="C:\Users\player\AppData\Local\Programs\Python\Python313\python.exe"; $t="C:\Users\player\poke3ds\music"
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ? { $_.CommandLine -like "*poke3ds\music\play.py*" } | % { Stop-Process -Id $_.ProcessId -Force }
$r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="cmd /c set PYTHONUTF8=1&& `"$py`" -u `"$t\play.py`" `"$Dir`" $Vol > `"$t\play.out`" 2>&1"; ProcessStartupInformation=(New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0})}
"music pid $($r.ProcessId)"
