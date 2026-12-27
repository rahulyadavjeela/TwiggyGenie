$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting Twiggy Genie Backend on http://127.0.0.1:8000 ..."
$backendProc = Start-Process -FilePath "python" -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "$Root\backend" -PassThru -WindowStyle Minimized

Write-Host "Starting Twiggy Genie Frontend on http://localhost:3000 ..."
$frontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run dev" -WorkingDirectory "$Root\frontend" -PassThru -WindowStyle Minimized

"$($backendProc.Id)`n$($frontendProc.Id)" | Out-File -FilePath "$Root\.twiggy_pids" -Encoding ascii
Write-Host "Started! Backend PID: $($backendProc.Id), Frontend PID: $($frontendProc.Id)"
Write-Host "Backend:  http://127.0.0.1:8000"
Write-Host "MCP:      http://127.0.0.1:8000/mcp"
Write-Host "Frontend: http://localhost:3000"
