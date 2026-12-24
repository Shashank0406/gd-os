# Write a plain SQL dump of the café database. This does not stop the API.
# Uses cmd redirection so Windows PowerShell does not rewrite the dump as UTF-16.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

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
$db = Read-EnvValue "POSTGRES_DB" "gdos"
New-Item -ItemType Directory -Force -Path (Join-Path $root "backups") | Out-Null
$stamp = [DateTime]::UtcNow.ToString("yyyyMMddTHHmmssZ")
$out = Join-Path $root "backups\$db-$stamp.sql"
$partial = "$out.partial"

cmd /c "docker compose exec -T postgres pg_dump -U $user -d $db --no-owner --no-acl > `"$partial`""
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $partial) -or (Get-Item $partial).Length -eq 0) {
  if (Test-Path $partial) {
    Remove-Item $partial
  }
  Write-Error "Backup file is empty"
  exit 1
}
Move-Item $partial $out
Write-Output $out
