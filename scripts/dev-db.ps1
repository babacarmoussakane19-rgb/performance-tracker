<#
.SYNOPSIS
  Runs a private PostgreSQL cluster for local development, without Docker and
  without touching any PostgreSQL service already installed on the machine.

.EXAMPLE
  .\scripts\dev-db.ps1 start
  .\scripts\dev-db.ps1 stop
  .\scripts\dev-db.ps1 status

  The cluster only listens on 127.0.0.1:5433 and trusts local connections, so it
  is for development only. Data lives in %LOCALAPPDATA%\performance-tracker\pgdata.
#>
param(
    [ValidateSet('start', 'stop', 'status')]
    [string]$Action = 'start',
    [int]$Port = 5433
)

$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'performance-tracker'
$data = Join-Path $root 'pgdata'
$log = Join-Path $root 'postgres.log'

$bin = $null
$onPath = Get-Command pg_ctl -ErrorAction SilentlyContinue
if ($onPath) {
    $bin = Split-Path $onPath.Source
} else {
    $install = Get-ChildItem "$env:ProgramFiles\PostgreSQL" -Directory -ErrorAction SilentlyContinue |
        Where-Object { Test-Path (Join-Path $_.FullName 'bin\pg_ctl.exe') } |
        Sort-Object { [int]($_.Name -replace '\D', '') } -Descending |
        Select-Object -First 1
    if ($install) { $bin = Join-Path $install.FullName 'bin' }
}
if (-not $bin) { throw 'PostgreSQL binaries not found. Install PostgreSQL 14+ or use Docker Compose.' }

function Test-Running {
    & "$bin\pg_ctl.exe" -D $data status | Out-Null
    return $LASTEXITCODE -eq 0
}

switch ($Action) {
    'status' {
        if (Test-Running) { "running on 127.0.0.1:$Port" } else { 'stopped' }
    }
    'stop' {
        if (Test-Running) { & "$bin\pg_ctl.exe" -D $data -m fast stop }
    }
    'start' {
        New-Item -ItemType Directory -Force $root | Out-Null
        if (-not (Test-Path (Join-Path $data 'PG_VERSION'))) {
            & "$bin\initdb.exe" -D $data -U tracker -A trust -E UTF8 --locale=C | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'initdb failed' }
        }
        if (-not (Test-Running)) {
            # Start-Process keeps the server from holding this console open.
            $options = "-D `"$data`" -l `"$log`" -w -o `"-p $Port -c listen_addresses=127.0.0.1`" start"
            $p = Start-Process "$bin\pg_ctl.exe" -ArgumentList $options -WindowStyle Hidden -PassThru
            $p.WaitForExit(60000) | Out-Null
            if (-not (Test-Running)) { throw "PostgreSQL did not start, see $log" }
        }
        foreach ($db in 'performance_tracker', 'performance_tracker_test') {
            $exists = & "$bin\psql.exe" -h 127.0.0.1 -p $Port -U tracker -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$db'"
            if ($exists -ne '1') { & "$bin\createdb.exe" -h 127.0.0.1 -p $Port -U tracker $db }
        }
        "PostgreSQL ready: postgresql+psycopg2://tracker@127.0.0.1:$Port/performance_tracker"
    }
}
