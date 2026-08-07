param(
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$LauncherPath = Join-Path $PSScriptRoot "launch-ruinedfooocus-studio.ps1"
$IconPath = Join-Path $ProjectRoot "html\ruinedfooocus_studio.ico"
$PowerShellPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$DesktopPath = [Environment]::GetFolderPath("Desktop")
$ShortcutPath = Join-Path $DesktopPath "RuinedFooocus Studio.lnk"

foreach ($requiredPath in @($LauncherPath, $IconPath, $PowerShellPath)) {
    if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
        throw "Required launcher file was not found: $requiredPath"
    }
}

if ((Test-Path -LiteralPath $ShortcutPath) -and -not $Force) {
    throw "The shortcut already exists at $ShortcutPath. Run again with -Force to replace it."
}

$wshShell = New-Object -ComObject WScript.Shell
$shortcut = $wshShell.CreateShortcut($ShortcutPath)
$shortcut.TargetPath = $PowerShellPath
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$LauncherPath`""
$shortcut.WorkingDirectory = $ProjectRoot
$shortcut.IconLocation = "$IconPath,0"
$shortcut.Description = "Launch RuinedFooocus FLUX.2 Studio"
$shortcut.WindowStyle = 7
$shortcut.Save()

Write-Output $ShortcutPath
