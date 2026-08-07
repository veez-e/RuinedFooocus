param(
    [switch]$ServerOnly
)

$ErrorActionPreference = "Stop"
$StudioUrl = "http://127.0.0.1:7865/"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonPath = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$LaunchScript = Join-Path $ProjectRoot "launch.py"
$LogRoot = Join-Path $env:LOCALAPPDATA "RuinedFooocus\logs"

function Get-StudioState {
    try {
        $response = Invoke-WebRequest -Uri $StudioUrl -UseBasicParsing -TimeoutSec 2
        if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) {
            if ($response.Content -match "RuinedFooocus") {
                return "ready"
            }
            return "occupied"
        }
    }
    catch {
        return "down"
    }
    return "down"
}

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Show-LauncherError {
    param([string]$Message)

    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show(
        $Message,
        "RuinedFooocus Studio",
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Error
    ) | Out-Null
}

function Start-StudioServer {
    if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) {
        throw "RuinedFooocus Python environment was not found at $PythonPath"
    }
    if (-not (Test-Path -LiteralPath $LaunchScript -PathType Leaf)) {
        throw "RuinedFooocus launcher was not found at $LaunchScript"
    }

    New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $stdoutPath = Join-Path $LogRoot "studio-$stamp.stdout.log"
    $stderrPath = Join-Path $LogRoot "studio-$stamp.stderr.log"

    Start-Process `
        -FilePath $PythonPath `
        -ArgumentList @("launch.py", "--offline", "--port", "7865") `
        -WorkingDirectory $ProjectRoot `
        -RedirectStandardOutput $stdoutPath `
        -RedirectStandardError $stderrPath `
        -WindowStyle Hidden | Out-Null
}

if ($ServerOnly) {
    $state = Get-StudioState
    if ($state -eq "ready") {
        exit 0
    }
    if ($state -eq "occupied") {
        exit 2
    }
    if (-not (Test-Administrator)) {
        exit 3
    }

    try {
        Start-StudioServer
        exit 0
    }
    catch {
        $_ | Out-String | Set-Content -LiteralPath (Join-Path $env:TEMP "ruinedfooocus-launch-error.txt")
        exit 1
    }
}

$initialState = Get-StudioState
if ($initialState -eq "ready") {
    Start-Process $StudioUrl
    exit 0
}
if ($initialState -eq "occupied") {
    Show-LauncherError "Port 7865 is already being used by another application. Close that application, then try again."
    exit 2
}

try {
    if (Test-Administrator) {
        Start-StudioServer
    }
    else {
        $powerShellPath = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
        $elevatedArguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`" -ServerOnly"
        $elevatedProcess = Start-Process `
            -FilePath $powerShellPath `
            -ArgumentList $elevatedArguments `
            -Verb RunAs `
            -Wait `
            -PassThru

        if ($elevatedProcess.ExitCode -ne 0) {
            throw "The elevated launcher exited with code $($elevatedProcess.ExitCode)."
        }
    }
}
catch {
    Show-LauncherError "RuinedFooocus could not be started. Approve the Windows security prompt and try again.`n`n$($_.Exception.Message)"
    exit 1
}

$deadline = (Get-Date).AddSeconds(120)
do {
    Start-Sleep -Milliseconds 750
    $state = Get-StudioState
    if ($state -eq "ready") {
        Start-Process $StudioUrl
        exit 0
    }
    if ($state -eq "occupied") {
        Show-LauncherError "Port 7865 was claimed by another application while RuinedFooocus was starting."
        exit 2
    }
} while ((Get-Date) -lt $deadline)

Show-LauncherError "RuinedFooocus did not become ready within two minutes. Check $LogRoot for the latest startup log."
exit 1
