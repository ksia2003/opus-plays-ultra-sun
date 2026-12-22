# Everything down, gently: the host quits by itself (see "quit" in host.py), then the emulator.
$t="C:\Users\player\poke3ds\t"; echo '{"id":"quit","op":"quit"}' | & "C:\Users\player\AppData\Local\Programs\Python\Python313\python.exe" "$t\ask.py" 8 2>$null | Out-Null; Start-Sleep 1
Get-CimInstance Win32_Process | ? { $_.Name -eq 'python.exe' -and $_.CommandLine -like "*poke3ds\t\*" } | % { Stop-Process -Id $_.ProcessId -Force; "$($_.Name) $($_.ProcessId)" }
Get-Process azahar -ErrorAction SilentlyContinue | ? { $_.Path -like "C:\Users\player\poke3ds\*" } | % { $_.Kill(); "azahar $($_.Id)" }
# the page covers the empty picture until the next host says the game is back
$v="C:\Users\player\poke3ds\overlay\data\state.json"; if(Test-Path $v){ $j=[IO.File]::ReadAllText($v); $j=if($j -match '"down": (true|false)'){ $j -replace '"down": (true|false)','"down": true' } else { $j -replace '^\{','{"down": true, ' }; [IO.File]::WriteAllText($v,$j,(New-Object Text.UTF8Encoding $false)) }
