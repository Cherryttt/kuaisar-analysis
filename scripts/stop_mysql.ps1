# Stop the project-local MySQL instance started by start_mysql.ps1.
param([int]$Port = 13308)
$ErrorActionPreference = "Stop"
& mysqladmin --protocol=TCP --host=127.0.0.1 "--port=$Port" --user=root shutdown
if ($LASTEXITCODE -ne 0) {
    Write-Output "No MySQL instance answering on 127.0.0.1:$Port"
    exit 1
}
Write-Output "MySQL on 127.0.0.1:$Port shut down"
