param(
    [int]$Concurrency = 16,
    [int]$MaxTokens = 1
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$stdout = Join-Path $env:TEMP "firewall-corpus-$stamp.out.log"
$stderr = Join-Path $env:TEMP "firewall-corpus-$stamp.err.log"
$pidFile = Join-Path $env:TEMP 'firewall-corpus-current.pid'
$runFile = Join-Path $env:TEMP 'firewall-corpus-current.json'

$supervisorId = & (Join-Path $PSScriptRoot 'start-native-firewall-supervisor.ps1')

$existing = Get-CimInstance Win32_Process |
    Where-Object { $_.Name -like 'python*.exe' -and $_.CommandLine -like '*corpus_bench*' }
if ($existing) {
    if (Test-Path -LiteralPath $runFile) {
        $state = Get-Content -LiteralPath $runFile | ConvertFrom-Json
        $state.supervisor_pid = $supervisorId
        $state | ConvertTo-Json | Set-Content -LiteralPath $runFile -Encoding utf8
        Get-Content -LiteralPath $runFile
        exit 0
    }
    throw "corpus_bench is already running (PID $($existing.ProcessId -join ','))"
}

$env:PYTHONIOENCODING = 'utf-8'
$env:LLM_PROTECTED_URL = 'http://127.0.0.1:11435'
$arguments = @(
    'backend\manage.py',
    'corpus_bench',
    '--arms', 'protected',
    '--concurrency', [Math]::Max(1, $Concurrency).ToString(),
    '--max-tokens', [Math]::Max(1, $MaxTokens).ToString()
)
$benchmark = Start-Process -FilePath $python `
    -ArgumentList $arguments `
    -WorkingDirectory $root `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -WindowStyle Hidden `
    -PassThru

Set-Content -LiteralPath $pidFile -Value $benchmark.Id -Encoding ascii
@{
    benchmark_pid = $benchmark.Id
    supervisor_pid = $supervisorId
    stdout = $stdout
    stderr = $stderr
    started_at = (Get-Date).ToUniversalTime().ToString('o')
} | ConvertTo-Json | Set-Content -LiteralPath $runFile -Encoding utf8

Get-Content -LiteralPath $runFile
