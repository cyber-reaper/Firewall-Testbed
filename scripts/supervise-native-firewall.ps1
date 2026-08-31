param(
    [int]$PollSeconds = 10
)

$ErrorActionPreference = 'Continue'

$testbedRoot = Split-Path -Parent $PSScriptRoot
$workspaceRoot = Split-Path -Parent $testbedRoot
$firewallRoot = Join-Path $workspaceRoot 'FirewallAgent'
$exe = Join-Path $firewallRoot 'target\release\firewall-agent.exe'
$config = 'configs\firewall-agent.governed.toml'
$log = Join-Path $env:TEMP 'fa-gateway-supervised.log'
$err = Join-Path $env:TEMP 'fa-gateway-supervised.err'

function Test-GatewayHealth {
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8092/healthz' -TimeoutSec 3
        return $health.status -eq 'healthy'
    } catch {
        return $false
    }
}

while ($true) {
    $process = Get-Process -Name 'firewall-agent' -ErrorAction SilentlyContinue
    if (-not $process) {
        Start-Process -FilePath $exe `
            -ArgumentList '--config', $config, 'run' `
            -WorkingDirectory $firewallRoot `
            -RedirectStandardOutput $log `
            -RedirectStandardError $err `
            -WindowStyle Hidden | Out-Null

        for ($attempt = 0; $attempt -lt 30; $attempt++) {
            Start-Sleep -Seconds 4
            if (Test-GatewayHealth) {
                break
            }
        }
    }
    Start-Sleep -Seconds ([Math]::Max(2, $PollSeconds))
}
