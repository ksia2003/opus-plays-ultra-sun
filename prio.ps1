# prio.ps1 : the game, OBS and our own helpers are served before everything else on this PC (WSL included)
Get-Process azahar,obs64 -ErrorAction SilentlyContinue | % { try { $_.PriorityClass='High' } catch { "$($_.ProcessName): $($_.Exception.Message)" } }
Get-CimInstance Win32_Process | ? { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'poke3ds\\(t\\host|music\\play)\.py' } | % { try { (Get-Process -Id $_.ProcessId).PriorityClass='High' } catch { $_.Exception.Message } }
Get-Process obs-browser-page,audiodg -ErrorAction SilentlyContinue | % { try { $_.PriorityClass='AboveNormal' } catch {} }
Get-Process azahar,obs64,python -ErrorAction SilentlyContinue | % { "$($_.ProcessName) $($_.Id) $($_.PriorityClass)" }
