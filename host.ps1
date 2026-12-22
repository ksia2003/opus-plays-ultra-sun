$t="C:\Users\player\poke3ds\t"; $py="C:\Users\player\AppData\Local\Programs\Python\Python313\python.exe"
echo '{"id":"quit","op":"quit"}' | & $py "$t\ask.py" 8 2>$null | Out-Null; Start-Sleep 1
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ? { $_.CommandLine -like "*poke3ds\t\host.py*" } | % { Stop-Process -Id $_.ProcessId -Force }
Remove-Item "$t\host.out" -ErrorAction SilentlyContinue
# started through WMI so that it does not end with the SSH session
$r=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="cmd /c set PYTHONUTF8=1&& `"$py`" -u `"$t\host.py`" > `"$t\host.out`" 2>&1"; ProcessStartupInformation=(New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0})}
for($i=0;$i -lt 40;$i++){ Start-Sleep -Milliseconds 300; $o=Get-Content "$t\host.out" -Raw -ErrorAction SilentlyContinue; if($o){ break } }
"host pid $($r.ProcessId): $o"
