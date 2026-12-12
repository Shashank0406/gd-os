# Opt-in shell for ONE test PC. This does not change the CCBoot image.
# It does not disable Task Manager. A separate local admin account is the recovery path.
# Run from an elevated PowerShell on the test PC only:
#   .\install-player-shell.ps1 -PlayerName gdosplayer -AgentPath C:\GD\gdos-agent.exe -Apply

param(
    [string]$PlayerName = "gdosplayer",
    [string]$AgentPath = "",
    [switch]$Apply
)

$ErrorActionPreference = "Stop"

if (-not $Apply) {
    Write-Host "No change made. Re-run with -Apply on the one test PC after you have read DEPLOYMENT.md."
    exit 0
}

if (-not (Test-Path -LiteralPath $AgentPath)) {
    throw "AgentPath must be the gdos-agent.exe on this test PC."
}

$existing = Get-LocalUser -Name $PlayerName -ErrorAction SilentlyContinue
if (-not $existing) {
    $password = Read-Host "Password for the standard player account" -AsSecureString
    New-LocalUser -Name $PlayerName -Password $password -PasswordNeverExpires -AccountNeverExpires | Out-Null
}

$sid = (New-Object System.Security.Principal.NTAccount($PlayerName)).Translate([System.Security.Principal.SecurityIdentifier]).Value
$profile = "Registry::HKEY_USERS\$sid\Software\Microsoft\Windows NT\CurrentVersion\Winlogon"
if (-not (Test-Path $profile)) {
    throw "Sign in once as $PlayerName so Windows creates that user's registry hive, then run this again."
}

New-ItemProperty -Path $profile -Name "Shell" -Value $AgentPath -PropertyType String -Force | Out-Null
Write-Host "The next sign-in for $PlayerName starts $AgentPath."
Write-Host "Recovery: sign in as the local admin and set that user's Shell back to explorer.exe."
Write-Host "Task Manager was not disabled."
