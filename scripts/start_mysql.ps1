# Start an isolated MySQL 8 instance bound to localhost only, using the
# project-local data directory (.mysql, git-ignored). Safe to re-run.
# Requires MySQL 8 binaries (mysqld, mysqladmin) on PATH.
param(
    [int]$Port = 13308,
    [switch]$PrintCommand  # dry run: initialise if needed, print the command, do not launch
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
# mysqld on Windows can silently exit when --datadir is a deeply nested
# non-ASCII path. Keep the isolated instance in a short ASCII temp path.
$data = Join-Path ([System.IO.Path]::GetTempPath()) "kuaisar-mysql-$Port"
$pidFile = Join-Path $data "mysqld.pid"
$errorLog = Join-Path $data "mysqld.log"

function Test-Server {
    # Native commands writing to stderr are fatal under ErrorActionPreference=Stop
    # in Windows PowerShell 5.1, so relax it while probing.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & mysqladmin --protocol=TCP --host=127.0.0.1 "--port=$Port" --connect-timeout=2 --user=root ping 2>$null | Out-Null
        return $LASTEXITCODE -eq 0
    } finally {
        $ErrorActionPreference = $previous
    }
}

if (Test-Server) {
    Write-Output "MySQL already answering on 127.0.0.1:$Port"
    exit 0
}

if (-not (Test-Path (Join-Path $data "mysql"))) {
    New-Item -ItemType Directory -Force -Path $data | Out-Null
    & mysqld --no-defaults --initialize-insecure "--datadir=$data"
    if ($LASTEXITCODE -ne 0) { throw "mysqld --initialize-insecure failed" }
}

$arguments = @(
    "--no-defaults",
    "--datadir=`"$data`"",
    "--port=$Port",
    "--bind-address=127.0.0.1",
    "--mysqlx=0",
    "--skip-name-resolve",
    "--local-infile=1",
    "--pid-file=`"$pidFile`"",
    "--log-error=`"$errorLog`""
) -join " "
$exe = (Get-Command mysqld -ErrorAction Stop).Source

if ($PrintCommand) {
    Write-Output $exe
    Write-Output $arguments
    exit 0
}

# Start-Process is avoided on purpose: it fails when the environment holds two
# variables that differ only by case (for example HTTPS_PROXY / https_proxy).
# ShellExecute passes the environment block through untouched.
$startInfo = New-Object System.Diagnostics.ProcessStartInfo
$startInfo.FileName = $exe
$startInfo.Arguments = $arguments
$startInfo.WorkingDirectory = $root
$startInfo.UseShellExecute = $true
$startInfo.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden
[System.Diagnostics.Process]::Start($startInfo) | Out-Null

$deadline = (Get-Date).AddSeconds(90)
while ((Get-Date) -lt $deadline) {
    if (Test-Server) {
        Write-Output "MySQL ready on 127.0.0.1:$Port (root, no password). Run scripts/stop_mysql.ps1 when done."
        exit 0
    }
    Start-Sleep -Seconds 1
}
throw "MySQL did not become ready within 90s; see $errorLog"
