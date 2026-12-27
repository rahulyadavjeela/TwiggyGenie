$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = "$Root\.twiggy_pids"
if (Test-Path $PidFile) {
    Get-Content $PidFile | ForEach-Object {
        if ($_ -match "^\d+$") {
            Stop-Process -Id ([int]$_) -Force -ErrorAction SilentlyContinue
        }
    }
    Remove-Item $PidFile -Force
    Write-Host "Stopped Twiggy Genie processes."
} else {
    Write-Host "No .twiggy_pids file found."
}
