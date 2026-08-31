$ErrorActionPreference = 'Stop'

$supervisorScript = Join-Path $PSScriptRoot 'supervise-native-firewall.ps1'
$existing = Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -like '*supervise-native-firewall.ps1*' }
if ($existing) {
    $supervisorId = @($existing)[0].ProcessId
} else {
    $supervisor = Start-Process -FilePath 'powershell.exe' `
        -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
            "`"$supervisorScript`"" `
        -WindowStyle Hidden `
        -PassThru
    $supervisorId = $supervisor.Id
}

Set-Content -LiteralPath (Join-Path $env:TEMP 'fa-supervisor-current.pid') `
    -Value $supervisorId `
    -Encoding ascii
Write-Output $supervisorId
