# ARASAKA GIGS // desinstalador Windows
# powershell -ExecutionPolicy Bypass -File uninstall.ps1
$App  = 'arasaka-gigs'
$Data = Join-Path $env:LOCALAPPDATA $App
$Bin  = Join-Path $Data 'bin'
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like "*$Data*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
foreach ($l in @((Join-Path ([Environment]::GetFolderPath('Programs')) 'Arasaka Gigs.lnk'),
                 (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Arasaka Gigs.lnk'))) {
    if (Test-Path $l) { Remove-Item -Force $l }
}

$up = [Environment]::GetEnvironmentVariable('Path', 'User')
[Environment]::SetEnvironmentVariable('Path', (($up -split ';' | Where-Object { $_ -and $_ -ne $Bin }) -join ';'), 'User')
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Data
Write-Host " ■ ARASAKA GIGS REMOVIDO (os seus dados foram mantidos)" -ForegroundColor Red
