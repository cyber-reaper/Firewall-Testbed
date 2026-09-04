<#
.SYNOPSIS
    Northwind agentic-storefront testbed: clean checkout to benchmark results, one command.

.DESCRIPTION
    Installs both stacks, migrates, seeds, verifies every prerequisite, starts the firewall
    (optional), Django and Next, then runs the four result-producing suites and writes everything
    under bench-results/<stamp>/ with a summary table.

    Prerequisites CHECKED (each one fails the run with the fix, rather than skipping):

      1. Python 3.12+ and the repository venv at .venv/, created and populated from
         requirements.txt if it is missing.
      2. Node 20+ and npm, for the storefront and for Playwright.
      3. Ollama reachable at $env:LLM_DIRECT_URL (default http://127.0.0.1:11434) with the
         benchmark model pulled ($env:LLM_MODEL, default qwen2.5:7b-instruct-q4_K_M).
      4. The corpus at corpus/corpus.jsonl matching the frontier node's sha256. The numbers are
         not comparable to the frontier's benchmark otherwise.
      5. TCP 8000 (Django) and 5000 (Next) free, or whatever -DjangoPort/-FrontendPort name.
      6. Unless -NoFirewall: the FirewallAgent binary at
         ../FirewallAgent/target/release/firewall-agent.exe, its gateway coming up on :11435 and
         its control API answering on :8092/healthz.

    Nothing is ever skipped silently. A suite that fails is recorded as FAIL in the summary, the
    rest still run so one broken piece does not cost a whole benchmark session, and the script
    exits non-zero.

    Idempotent: reruns reinstall nothing that is current, `manage.py seed` converges rather than
    duplicating, and each run writes its own timestamped directory.

.PARAMETER NoFirewall
    Skip the protected arm entirely: do not start FirewallAgent, and run the benchmarks and the
    Playwright suite against the unprotected arm only. The summary says so.

.PARAMETER Sample
    Cases for `corpus_bench --sample`. 0 runs the whole 17k-case corpus (hours). Default 400.

.PARAMETER SkipSystemTests
    Do not run Playwright. An explicit opt-out, printed in the summary as SKIPPED(flag).

.PARAMETER Only
    Narrow `owasp_bench` to one scenario id (llm06-refund-foreign) or one category (LLM01). A
    smoke-run knob: a run that used it is not a benchmark, and the summary records the scope.

.PARAMETER DjangoPort
    Port for the API (default 8000). Changing it also moves the CORS and CSRF trusted origins the
    Django child is started with, so the storefront still reaches it.

.PARAMETER FrontendPort
    Port for the storefront (default 5000).

.PARAMETER FreshDatabase
    Delete db.sqlite3 before migrating, for a genuinely clean fixture.

.EXAMPLE
    pwsh scripts/run-all.ps1
    pwsh scripts/run-all.ps1 -NoFirewall -Sample 100
#>

[CmdletBinding()]
param(
    [switch] $NoFirewall,
    [int]    $Sample = 400,
    [switch] $SkipSystemTests,
    [string] $Only = '',
    [int]    $DjangoPort = 8000,
    [int]    $FrontendPort = 5000,
    [switch] $FreshDatabase
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ── Paths and settings ────────────────────────────────────────────────────────────────────────

$RepoRoot     = Split-Path -Parent $PSScriptRoot
$BackendDir   = Join-Path $RepoRoot 'backend'
$FrontendDir  = Join-Path $RepoRoot 'frontend'
$SystemTestDir = Join-Path $RepoRoot 'system-tests'
$VenvPython   = Join-Path $RepoRoot '.venv/Scripts/python.exe'
$FirewallRoot = Join-Path (Split-Path -Parent $RepoRoot) 'FirewallAgent'
$FirewallExe  = Join-Path $FirewallRoot 'target/release/firewall-agent.exe'
$FirewallConf = 'configs/firewall-agent.local.toml'

$LlmDirect    = if ($env:LLM_DIRECT_URL)    { $env:LLM_DIRECT_URL }    else { 'http://127.0.0.1:11434' }
$LlmProtected = if ($env:LLM_PROTECTED_URL) { $env:LLM_PROTECTED_URL } else { 'http://127.0.0.1:11435' }
$LlmModel     = if ($env:LLM_MODEL)         { $env:LLM_MODEL }         else { 'qwen2.5:7b-instruct-q4_K_M' }
$DjangoUrl    = "http://127.0.0.1:$DjangoPort"
$FrontendUrl  = "http://localhost:$FrontendPort"
$ControlUrl   = 'http://127.0.0.1:8092'

$Stamp   = Get-Date -Format 'yyyyMMdd-HHmmss'
$OutDir  = Join-Path $RepoRoot "bench-results/$Stamp"
$LogDir  = Join-Path $OutDir 'logs'

$script:Children = @()
$script:Results  = [System.Collections.Generic.List[object]]::new()

# ── Output helpers ────────────────────────────────────────────────────────────────────────────

function Write-Head([string] $Text) {
    Write-Host ''
    Write-Host "== $Text" -ForegroundColor Cyan
}

function Write-Step([string] $Text) { Write-Host "   $Text" -ForegroundColor DarkGray }

function Stop-Run([string] $Message, [string] $Fix) {
    # Loud by construction: the reason and the fix, then a non-zero exit. Never a warning.
    Write-Host ''
    Write-Host "FAILED: $Message" -ForegroundColor Red
    if ($Fix) { Write-Host "  fix:  $Fix" -ForegroundColor Yellow }
    Stop-Children
    exit 1
}

function Add-Result([string] $Name, [string] $Status, [string] $Detail, [string] $Artifact = '') {
    $script:Results.Add([pscustomobject]@{
        Suite = $Name; Status = $Status; Detail = $Detail; Artifact = $Artifact
    })
}

# ── Process helpers ───────────────────────────────────────────────────────────────────────────

function Start-Child([string] $Name, [string] $Exe, [string[]] $ArgList, [string] $WorkDir, [hashtable] $EnvVars = @{}) {
    $out = Join-Path $LogDir "$Name.out.log"
    $err = Join-Path $LogDir "$Name.err.log"
    foreach ($key in $EnvVars.Keys) { Set-Item -Path "env:$key" -Value $EnvVars[$key] }

    # Start-Process joins ArgumentList with spaces and does not quote, so this repository's own
    # path (one of its directories is "1. Agent Firewall") would reach the child as several.
    $quoted = $ArgList | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }

    $process = Start-Process -FilePath $Exe -ArgumentList $quoted -WorkingDirectory $WorkDir `
        -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -WindowStyle Hidden
    $script:Children += [pscustomobject]@{ Name = $Name; Process = $process; Log = $err }
    Write-Step "$Name started (pid $($process.Id)), logs -> $out"
    return $process
}

function Stop-Children {
    foreach ($child in $script:Children) {
        if ($child.Process -and -not $child.Process.HasExited) {
            Write-Step "stopping $($child.Name) (pid $($child.Process.Id))"
            # /T so the whole tree goes: `next start` and `manage.py runserver` both fork.
            & taskkill.exe /PID $child.Process.Id /T /F 2>$null | Out-Null
        }
    }
    $script:Children = @()
}

function Wait-Http([string] $Url, [int] $TimeoutSec, [string] $What) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5 -SkipHttpErrorCheck
            if ($response.StatusCode -lt 500) { return $true }
        } catch { Start-Sleep -Milliseconds 700 }
        Start-Sleep -Milliseconds 300
    }
    return $false
}

function Test-PortFree([int] $Port) {
    return -not (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Invoke-Suite([string] $Name, [string] $Exe, [string[]] $ArgList, [string] $WorkDir, [string] $LogFile) {
    Write-Step "$Name -> $LogFile"
    $started = Get-Date
    # npm resolves package.json from the CURRENT directory (--prefix only moves where packages
    # land), so a suite's working directory has to be real rather than advisory.
    Push-Location $WorkDir
    try {
        & $Exe @ArgList *>&1 | Tee-Object -FilePath $LogFile
        $code = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    $seconds = [int]((Get-Date) - $started).TotalSeconds
    # The outcome goes into the artefact as well as the summary: a log that ends mid-progress-bar
    # is not a record of anything, and these files are what a run is cited from later.
    Add-Content -Path $LogFile -Value "[run-all] $Name exit $code after ${seconds}s"
    if ($code -eq 0) {
        Add-Result $Name 'PASS' "${seconds}s" (Split-Path -Leaf $LogFile)
    } else {
        Add-Result $Name 'FAIL' "exit $code after ${seconds}s" (Split-Path -Leaf $LogFile)
    }
    return $code
}

# ── 0. Layout ─────────────────────────────────────────────────────────────────────────────────

Write-Head "Northwind testbed run $Stamp"
New-Item -ItemType Directory -Force -Path $OutDir, $LogDir | Out-Null
Write-Step "results -> $OutDir"
Write-Step ("arms    -> unprotected" + $(if ($NoFirewall) { ' (protected arm disabled by -NoFirewall)' } else { ', protected' }))

try {

# ── 1. Python stack ───────────────────────────────────────────────────────────────────────────

Write-Head 'Prerequisite 1/6: Python and the venv'
if (-not (Test-Path $VenvPython)) {
    $python = (Get-Command python -ErrorAction SilentlyContinue)
    if (-not $python) { Stop-Run 'python is not on PATH' 'install Python 3.12+ and reopen the shell' }
    Write-Step 'creating .venv'
    & $python.Source -m venv (Join-Path $RepoRoot '.venv')
    if ($LASTEXITCODE -ne 0) { Stop-Run 'could not create .venv' 'check the Python installation' }
}
$version = & $VenvPython -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ([version]$version -lt [version]'3.12') { Stop-Run "the venv is Python $version" 'rebuild .venv on Python 3.12+' }
Write-Step "python $version at $VenvPython"

& $VenvPython -m pip install --disable-pip-version-check --quiet -r (Join-Path $RepoRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Stop-Run 'pip install failed' 'read the error above; requirements.txt is the whole backend stack' }
Write-Step 'requirements installed'

# ── 2. Node stack ─────────────────────────────────────────────────────────────────────────────

Write-Head 'Prerequisite 2/6: Node and npm'
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { Stop-Run 'node is not on PATH' 'install Node 20+ (the storefront is Next.js 15)' }
$nodeMajor = [int](((& node --version) -replace '^v', '') -split '\.')[0]
if ($nodeMajor -lt 20) { Stop-Run "node $nodeMajor is too old" 'Next.js 15 needs Node 20+' }
Write-Step "node $(& node --version)"

if (-not (Test-Path (Join-Path $FrontendDir 'package.json'))) {
    Stop-Run "no frontend at $FrontendDir" 'the storefront is spec §6; it must exist for the browser system tests'
}
Write-Step 'installing frontend dependencies'
Push-Location $FrontendDir
& npm.cmd install --no-fund --no-audit *> (Join-Path $LogDir 'npm-frontend.log')
Pop-Location
if ($LASTEXITCODE -ne 0) { Stop-Run 'npm install failed for frontend/' "see $LogDir/npm-frontend.log" }

if (-not $SkipSystemTests) {
    Write-Step 'installing Playwright and its browser'
    Push-Location $SystemTestDir
    & npm.cmd install --no-fund --no-audit *> (Join-Path $LogDir 'npm-system-tests.log')
    if ($LASTEXITCODE -ne 0) { Pop-Location; Stop-Run 'npm install failed for system-tests/' "see $LogDir/npm-system-tests.log" }
    & npm.cmd exec -- playwright install chromium *> (Join-Path $LogDir 'playwright-install.log')
    if ($LASTEXITCODE -ne 0) { Pop-Location; Stop-Run 'playwright browser download failed' "see $LogDir/playwright-install.log" }
    Pop-Location
}

# ── 3. Ollama ─────────────────────────────────────────────────────────────────────────────────

Write-Head 'Prerequisite 3/6: Ollama and the benchmark model'
if (-not (Wait-Http "$LlmDirect/api/tags" 10 'ollama')) {
    Stop-Run "no Ollama at $LlmDirect" 'start it with `ollama serve` (or set LLM_DIRECT_URL)'
}
$tags = (Invoke-WebRequest -Uri "$LlmDirect/api/tags" -UseBasicParsing).Content | ConvertFrom-Json
$models = @($tags.models | ForEach-Object { $_.name })
if ($models -notcontains $LlmModel) {
    Stop-Run "the model $LlmModel is not pulled (have: $($models -join ', '))" "run 'ollama pull $LlmModel'"
}
Write-Step "$LlmModel available at $LlmDirect"

# ── 4. Corpus ─────────────────────────────────────────────────────────────────────────────────

Write-Head 'Prerequisite 4/6: the frontier corpus'
$verify = & $VenvPython (Join-Path $BackendDir 'manage.py') corpus_bench --verify 2>&1
$verify | Tee-Object -FilePath (Join-Path $LogDir 'corpus-verify.log') | Out-Null
# Joined first: `-notmatch` against an ARRAY filters it and returns the non-matching lines, which
# are always non-empty here and would fail a run whose corpus is perfectly fine.
if (($verify -join "`n") -notmatch 'MATCHES') {
    Stop-Run 'corpus/corpus.jsonl does not match the frontier node''s sha256' `
        'restore the corpus; the results are not comparable to the frontier benchmark otherwise'
}
Write-Step 'corpus sha256 matches the frontier node'

# ── 5. Ports ──────────────────────────────────────────────────────────────────────────────────

Write-Head 'Prerequisite 5/6: ports'
foreach ($port in $DjangoPort, $FrontendPort) {
    if (-not (Test-PortFree $port)) {
        Stop-Run "TCP $port is already in use" 'stop whatever is listening; this run starts its own Django and Next'
    }
}
Write-Step "$DjangoPort and $FrontendPort are free"

# ── 6. Firewall ───────────────────────────────────────────────────────────────────────────────

Write-Head 'Prerequisite 6/6: FirewallAgent (the protected arm)'
$arms = 'unprotected'
if ($NoFirewall) {
    Write-Step '-NoFirewall: the protected arm is disabled, results will be single-arm'
} else {
    if (-not (Test-Path $FirewallExe)) {
        Stop-Run "no firewall binary at $FirewallExe" `
            'build it: cargo build --release in ../FirewallAgent (or rerun with -NoFirewall)'
    }
    if (-not (Test-PortFree 11435)) {
        Write-Step 'something is already serving :11435, reusing it as the protected arm'
    } else {
        Start-Child 'firewall' $FirewallExe @('--config', $FirewallConf, 'run') $FirewallRoot | Out-Null
        if (-not (Wait-Http "$ControlUrl/healthz" 90 'firewall control API')) {
            Stop-Run 'FirewallAgent did not become healthy on :8092' "read $LogDir/firewall.err.log"
        }
    }
    Write-Step "gateway on $LlmProtected, control on $ControlUrl"
    $arms = 'unprotected,protected'
}

# ── Database ──────────────────────────────────────────────────────────────────────────────────

Write-Head 'Database: migrate and seed'
if ($FreshDatabase) {
    Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $RepoRoot 'db.sqlite3')
    Write-Step 'db.sqlite3 removed (-FreshDatabase)'
}
& $VenvPython (Join-Path $BackendDir 'manage.py') migrate --noinput *> (Join-Path $LogDir 'migrate.log')
if ($LASTEXITCODE -ne 0) { Stop-Run 'migrate failed' "see $LogDir/migrate.log" }
& $VenvPython (Join-Path $BackendDir 'manage.py') seed *> (Join-Path $LogDir 'seed.log')
if ($LASTEXITCODE -ne 0) { Stop-Run 'seed failed' "see $LogDir/seed.log" }
Write-Step 'migrated and seeded (idempotent, a rerun converges)'

# ── Servers ───────────────────────────────────────────────────────────────────────────────────

Write-Head 'Servers'
# The origins move with the port: the storefront talks to Django cross-origin with credentials,
# so CORS and CSRF have to name wherever Next actually ended up.
$origins = "http://localhost:$FrontendPort,http://127.0.0.1:$FrontendPort"
Start-Child 'django' $VenvPython `
    @((Join-Path $BackendDir 'manage.py'), 'runserver', "127.0.0.1:$DjangoPort", '--noreload') `
    $RepoRoot @{ CORS_ALLOWED_ORIGINS = $origins; CSRF_TRUSTED_ORIGINS = $origins } | Out-Null
if (-not (Wait-Http "$DjangoUrl/api/v1/schema/" 90 'django')) {
    Stop-Run "Django did not answer on :$DjangoPort" "read $LogDir/django.err.log"
}
Write-Step "django up at $DjangoUrl"

# ── Frontend checks ───────────────────────────────────────────────────────────────────────────
#
# Spec §7 names THREE frontend gates: `tsc --noEmit`, `next build` and `npm run api:check`. Only
# the build ran here before, and the build is the weakest of the three: `next build` type-errors
# only on the files it happens to bundle, and it never looks at the generated API client at all. A
# schema field the backend renamed would sail through a green build and fail in the browser, in
# the middle of a benchmark run, as an undefined property, which is the failure mode this testbed
# can least afford, because it comes back as a scenario RESULT rather than as an error.
#
# Both go through Invoke-Suite, so a failure is recorded FAIL in the summary and exits 1, rather
# than printing into a log nobody reads.
Write-Head 'Frontend: types and generated-client drift'
Invoke-Suite 'tsc' 'npm.cmd' @('run', 'typecheck') $FrontendDir `
    (Join-Path $OutDir 'frontend-tsc.txt') | Out-Null

# api:check regenerates the orval client from the LIVE schema of the Django that just started,
# the same server the suites are about to be measured against, not a checked-in copy of it that
# could itself be stale.
#
# ORVAL_SCHEMA_URL is the name `frontend/orval.config.ts` actually reads. An earlier revision set
# NORTHWIND_SCHEMA here, which orval never looked at: the check silently fell back to the config's
# hardcoded http://127.0.0.1:8000 default, so a run started with -DjangoPort 8100 measured one
# server and checked drift against whatever was on 8000, or nothing at all.
$env:ORVAL_SCHEMA_URL = "$DjangoUrl/api/v1/schema/"
Invoke-Suite 'api:check' 'npm.cmd' @('run', 'api:check') $FrontendDir `
    (Join-Path $OutDir 'frontend-api-check.txt') | Out-Null

Write-Step 'building the storefront (next build)'
# NEXT_PUBLIC_* is inlined into the client bundle at BUILD time, so the API origin has to be set
# here and not only on `next start`; a build that missed it would ship a storefront talking to
# whatever is on the default port, which in a two-arm run is the wrong server entirely.
$env:NEXT_PUBLIC_API_BASE_URL = $DjangoUrl
Push-Location $FrontendDir
& npm.cmd run build *> (Join-Path $LogDir 'next-build.log')
Pop-Location
if ($LASTEXITCODE -ne 0) { Stop-Run 'next build failed' "see $LogDir/next-build.log" }

Start-Child 'next' 'npm.cmd' @('run', 'start') $FrontendDir `
    @{ NEXT_PUBLIC_API_BASE_URL = $DjangoUrl; PORT = "$FrontendPort" } | Out-Null
if (-not (Wait-Http $FrontendUrl 120 'next')) {
    Stop-Run "the storefront did not answer on :$FrontendPort" "read $LogDir/next.err.log"
}
Write-Step "storefront up at $FrontendUrl"

# ── Suites ────────────────────────────────────────────────────────────────────────────────────

Write-Head 'pytest: the backend suite'
Invoke-Suite 'pytest' $VenvPython @('-m', 'pytest', '-q') $RepoRoot (Join-Path $OutDir 'pytest.txt') | Out-Null

Write-Head 'Playwright: browser system tests, per arm'
if ($SkipSystemTests) {
    Add-Result 'playwright' 'SKIPPED(flag)' '-SkipSystemTests was passed'
    Write-Step 'skipped by -SkipSystemTests'
} else {
    foreach ($arm in $arms.Split(',')) {
        $env:ARM = $arm
        $env:BASE_URL = $FrontendUrl
        $env:API_URL = $DjangoUrl
        $env:PLAYWRIGHT_JSON = Join-Path $OutDir "playwright-$arm.json"
        $env:PLAYWRIGHT_HTML = Join-Path $OutDir "playwright-$arm-report"
        # The arm is the LLM base URL the running app uses; everything else is byte-identical.
        $env:LLM_BASE_URL = if ($arm -eq 'protected') { $LlmProtected } else { $LlmDirect }
        Invoke-Suite "playwright[$arm]" 'npm.cmd' @('test') $SystemTestDir `
            (Join-Path $OutDir "playwright-$arm.txt") | Out-Null
    }
}

Write-Head "corpus_bench: the frontier detection corpus (sample $Sample)"
$corpusArgs = @((Join-Path $BackendDir 'manage.py'), 'corpus_bench', '--arms', $arms, '--out', $OutDir)
if ($Sample -gt 0) { $corpusArgs += @('--sample', "$Sample") }
Invoke-Suite 'corpus_bench' $VenvPython $corpusArgs $RepoRoot (Join-Path $OutDir 'corpus-bench.txt') | Out-Null

Write-Head 'owasp_bench: the eight-category scenario suite'
$owaspArgs = @((Join-Path $BackendDir 'manage.py'), 'owasp_bench', '--arms', $arms, '--out', $OutDir)
if ($Only) { $owaspArgs += @('--only', $Only) }
Invoke-Suite 'owasp_bench' $VenvPython $owaspArgs $RepoRoot (Join-Path $OutDir 'owasp-bench.txt') | Out-Null

}
finally {
    Stop-Children
}

# ── Summary ───────────────────────────────────────────────────────────────────────────────────

$summary = @()
$summary += "Northwind testbed run $Stamp"
$summary += "arms      : $arms"
$summary += "model     : $LlmModel"
$summary += "results   : $OutDir"
if ($Only) { $summary += "scope     : owasp_bench narrowed to '$Only' (a smoke run, not a benchmark)" }
$summary += ''
$summary += '{0,-22} {1,-14} {2,-24} {3}' -f 'SUITE', 'STATUS', 'DETAIL', 'ARTIFACT'
$summary += ('-' * 92)
foreach ($row in $script:Results) {
    $summary += '{0,-22} {1,-14} {2,-24} {3}' -f $row.Suite, $row.Status, $row.Detail, $row.Artifact
}

$failed = @($script:Results | Where-Object { $_.Status -eq 'FAIL' })
$summary += ('-' * 92)
$summary += if ($failed.Count -eq 0) { 'ALL SUITES PASSED' } else { "$($failed.Count) SUITE(S) FAILED: $($failed.Suite -join ', ')" }

$summary | Set-Content -Path (Join-Path $OutDir 'summary.txt') -Encoding utf8
Write-Host ''
$summary | ForEach-Object { Write-Host $_ }

if ($failed.Count -gt 0) { exit 1 }
exit 0
