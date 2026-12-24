# Replace one database from a SQL dump. The Docker volume is left in place.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($env:GD_OS_RESTORE_CONFIRM -ne "yes") {
  Write-Error "Refusing to restore. Set GD_OS_RESTORE_CONFIRM=yes to replace the target database."
  exit 2
}

$file = $args[0]
if (-not $file -or -not (Test-Path $file) -or (Get-Item $file).Length -eq 0) {
  Write-Error "Usage: scripts/restore.ps1 BACKUP.sql [database]"
  exit 2
}

function Read-EnvValue([string]$Key, [string]$Fallback) {
  $envFile = Join-Path $root ".env"
  if (-not (Test-Path $envFile)) {
    return $Fallback
  }
  $line = Get-Content $envFile | Where-Object { $_ -match "^$Key=" } | Select-Object -First 1
  if (-not $line) {
    return $Fallback
  }
  return $line.Substring($Key.Length + 1)
}

$user = Read-EnvValue "POSTGRES_USER" "gdos"
$target = if ($args[1]) { $args[1] } else { Read-EnvValue "POSTGRES_DB" "gdos" }
if ($target -in @("postgres", "template0", "template1")) {
  Write-Error "Refusing to replace the $target database."
  exit 2
}
if ($target -notmatch "^[A-Za-z_][A-Za-z0-9_]*$") {
  Write-Error "The database name must be letters, numbers, and underscores."
  exit 2
}

$sql = @"
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE datname = '$target' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS "$target";
CREATE DATABASE "$target";
"@
$sql | docker compose exec -T postgres psql -U $user -d postgres -v ON_ERROR_STOP=1
if ($LASTEXITCODE -ne 0) {
  exit $LASTEXITCODE
}
cmd /c "docker compose exec -T postgres psql -U $user -d $target -v ON_ERROR_STOP=1 < `"$file`""
if ($LASTEXITCODE -ne 0) {
  exit $LASTEXITCODE
}
Write-Output "Restored $file into $target"
