# Run once on the café PC, in the folder that contains gdos-agent.exe.
# Starts the GD client when that Windows user signs in after CCBoot.
# Do not run this as a Windows service.

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $here "gdos-agent.exe"
if (-not (Test-Path $exe)) {
    throw "gdos-agent.exe was not found next to this script."
}
$config = Join-Path $here "gdos-agent.json"
$example = Join-Path $here "gdos-agent.example.json"
if (-not (Test-Path $config) -and (Test-Path $example)) {
    Copy-Item $example $config
}
$startup = [Environment]::GetFolderPath("Startup")
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $startup "GD OS.lnk"))
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $here
$shortcut.Save()
Write-Output "GD OS will start at sign-in from $exe"
