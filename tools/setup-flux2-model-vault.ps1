#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateSet('Status', 'Stage', 'Verify', 'Promote')]
    [string]$Action = 'Status',

    [string]$StagingRoot = 'G:\ai\staging',

    [string]$ApprovedRoot = 'G:\ai\models\approved\comfyui',

    [switch]$AcceptFluxDevLicense
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$stagingRootFull = [System.IO.Path]::GetFullPath($StagingRoot).TrimEnd('\')
$approvedRootFull = [System.IO.Path]::GetFullPath($ApprovedRoot).TrimEnd('\')
$stageModelRoot = Join-Path $stagingRootFull 'downloads\models\flux2-dev'
$manifestRoot = Join-Path $stagingRootFull 'manifests'
$verificationPath = Join-Path $manifestRoot 'flux2-dev-nvfp4-verification.json'
$promotionReceiptPath = Join-Path $manifestRoot 'flux2-dev-nvfp4-promotion-receipt.json'

function Assert-SafeRoot {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name
    )

    $full = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    $driveRoot = [System.IO.Path]::GetPathRoot($full).TrimEnd('\')
    if ($full -eq $driveRoot) {
        throw "$Name cannot be a drive root: $full"
    }
}

function Assert-ContainedPath {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Root
    )

    $fullPath = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    $fullRoot = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    if (
        $fullPath -ne $fullRoot -and
        -not $fullPath.StartsWith("$fullRoot\", [System.StringComparison]::OrdinalIgnoreCase)
    ) {
        throw "Path escapes its expected root: $fullPath (root: $fullRoot)"
    }
}

function Write-JsonAtomically {
    param(
        [Parameter(Mandatory = $true)]$Value,
        [Parameter(Mandatory = $true)][string]$Path
    )

    $parent = Split-Path -Parent $Path
    [void](New-Item -ItemType Directory -Path $parent -Force)
    $temporary = "$Path.$([Guid]::NewGuid().ToString('N')).tmp"
    try {
        $Value | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $temporary -Encoding UTF8
        Move-Item -LiteralPath $temporary -Destination $Path -Force
    }
    finally {
        if (Test-Path -LiteralPath $temporary) {
            Remove-Item -LiteralPath $temporary -Force
        }
    }
}

function Get-PathDatabaseRecord {
    param(
        [Parameter(Mandatory = $true)][string]$Database,
        [Parameter(Mandatory = $true)][string]$Key
    )

    $databasePath = Join-Path $repoRoot "modules\pathdb\$Database"
    $content = Get-Content -LiteralPath $databasePath -Raw | ConvertFrom-Json
    $property = $content.PSObject.Properties[$Key]
    if ($null -eq $property) {
        throw "Missing model record '$Key' in $databasePath"
    }
    return $property.Value
}

function Get-ArtifactSpecs {
    $definitions = @(
        [ordered]@{
            role = 'transformer'
            database = 'checkpoint.json'
            key = 'checkpoints/flux2-dev-nvfp4-mixed.safetensors'
        },
        [ordered]@{
            role = 'text_encoder'
            database = 'clip.json'
            key = 'clip/mistral_3_small_flux2_fp4_mixed.safetensors'
        },
        [ordered]@{
            role = 'vae'
            database = 'vae.json'
            key = 'vae/flux2-vae.safetensors'
        }
    )

    $specs = @()
    foreach ($definition in $definitions) {
        $record = Get-PathDatabaseRecord -Database $definition.database -Key $definition.key
        foreach ($required in @('url', 'filename', 'revision', 'bytes', 'sha256', 'download_subdir', 'license', 'license_url')) {
            if ($null -eq $record.PSObject.Properties[$required]) {
                throw "Model record '$($definition.key)' is missing '$required'."
            }
        }
        if ([string]$record.url -match '/resolve/main/') {
            throw "Model record '$($definition.key)' is not pinned to an immutable revision."
        }
        if (-not ([string]$record.url).Contains("/resolve/$([string]$record.revision)/")) {
            throw "Model record '$($definition.key)' URL and revision disagree."
        }
        if ([string]$record.sha256 -notmatch '^[0-9a-f]{64}$') {
            throw "Model record '$($definition.key)' has an invalid SHA-256."
        }

        $stageDirectory = Join-Path $stageModelRoot ([string]$record.download_subdir)
        $destinationDirectory = Join-Path $approvedRootFull ([string]$record.download_subdir)
        $stagePath = Join-Path $stageDirectory ([string]$record.filename)
        $destinationPath = Join-Path $destinationDirectory ([string]$record.filename)
        Assert-ContainedPath -Path $stagePath -Root $stageModelRoot
        Assert-ContainedPath -Path $destinationPath -Root $approvedRootFull

        $specs += [pscustomobject][ordered]@{
            role = [string]$definition.role
            key = [string]$definition.key
            filename = [string]$record.filename
            url = [string]$record.url
            revision = [string]$record.revision
            bytes = [int64]$record.bytes
            sha256 = ([string]$record.sha256).ToLowerInvariant()
            license = [string]$record.license
            license_url = [string]$record.license_url
            stage_path = $stagePath
            destination_path = $destinationPath
        }
    }
    return $specs
}

function Get-FileSha256 {
    param([Parameter(Mandatory = $true)][string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Test-SafetensorsStructure {
    param([Parameter(Mandatory = $true)][string]$Path)

    $file = Get-Item -LiteralPath $Path
    if ($file.Length -lt 10) {
        throw "SafeTensors file is too short: $Path"
    }

    $stream = [System.IO.File]::Open(
        $Path,
        [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read,
        [System.IO.FileShare]::Read
    )
    try {
        $lengthBytes = New-Object byte[] 8
        if ($stream.Read($lengthBytes, 0, 8) -ne 8) {
            throw "Unable to read SafeTensors header length: $Path"
        }
        $headerLength = [System.BitConverter]::ToUInt64($lengthBytes, 0)
        if ($headerLength -lt 2 -or $headerLength -gt 268435456) {
            throw "Invalid SafeTensors header length $headerLength in $Path"
        }
        if ([uint64]$file.Length -lt (8 + $headerLength)) {
            throw "Truncated SafeTensors header in $Path"
        }

        $headerBytes = New-Object byte[] ([int]$headerLength)
        $offset = 0
        while ($offset -lt $headerBytes.Length) {
            $read = $stream.Read($headerBytes, $offset, $headerBytes.Length - $offset)
            if ($read -le 0) {
                throw "Truncated SafeTensors header in $Path"
            }
            $offset += $read
        }
        $utf8 = [System.Text.UTF8Encoding]::new($false, $true)
        $headerText = $utf8.GetString($headerBytes)
        $header = $headerText | ConvertFrom-Json
    }
    finally {
        $stream.Dispose()
    }

    $ranges = @()
    $tensorCount = 0
    foreach ($property in $header.PSObject.Properties) {
        if ($property.Name -eq '__metadata__') {
            continue
        }
        $tensor = $property.Value
        if (
            $null -eq $tensor.PSObject.Properties['dtype'] -or
            $null -eq $tensor.PSObject.Properties['shape'] -or
            $null -eq $tensor.PSObject.Properties['data_offsets']
        ) {
            throw "Invalid tensor entry '$($property.Name)' in $Path"
        }
        $dataOffsets = @($tensor.data_offsets)
        if ($dataOffsets.Count -ne 2) {
            throw "Invalid data offsets for '$($property.Name)' in $Path"
        }
        $start = [uint64]$dataOffsets[0]
        $end = [uint64]$dataOffsets[1]
        if ($end -lt $start) {
            throw "Reversed data offsets for '$($property.Name)' in $Path"
        }
        $ranges += [pscustomobject]@{ start = $start; end = $end; name = $property.Name }
        $tensorCount += 1
    }
    if ($tensorCount -eq 0) {
        throw "SafeTensors file contains no tensors: $Path"
    }

    $dataLength = [uint64]$file.Length - 8 - $headerLength
    $previousEnd = [uint64]0
    foreach ($range in ($ranges | Sort-Object start, end)) {
        if ([uint64]$range.start -lt $previousEnd) {
            throw "Overlapping tensor data near '$($range.name)' in $Path"
        }
        if ([uint64]$range.end -gt $dataLength) {
            throw "Tensor data exceeds the file boundary near '$($range.name)' in $Path"
        }
        if ([uint64]$range.end -gt $previousEnd) {
            $previousEnd = [uint64]$range.end
        }
    }
    if ($previousEnd -ne $dataLength) {
        throw "SafeTensors data length does not match its tensor ranges: $Path"
    }

    return [pscustomobject][ordered]@{
        valid = $true
        header_bytes = [uint64]$headerLength
        tensor_count = $tensorCount
        data_bytes = $dataLength
    }
}

function Test-Artifact {
    param([Parameter(Mandatory = $true)]$Spec)

    if (-not (Test-Path -LiteralPath $Spec.stage_path -PathType Leaf)) {
        throw "Missing staged artifact: $($Spec.stage_path)"
    }
    $file = Get-Item -LiteralPath $Spec.stage_path
    if ([int64]$file.Length -ne [int64]$Spec.bytes) {
        throw "Size mismatch for $($Spec.filename): expected $($Spec.bytes), got $($file.Length)."
    }
    $structure = Test-SafetensorsStructure -Path $Spec.stage_path
    $sha256 = Get-FileSha256 -Path $Spec.stage_path
    if ($sha256 -ne $Spec.sha256) {
        throw "SHA-256 mismatch for $($Spec.filename): expected $($Spec.sha256), got $sha256."
    }
    return [pscustomobject][ordered]@{
        role = $Spec.role
        filename = $Spec.filename
        path = $Spec.stage_path
        bytes = [int64]$file.Length
        sha256 = $sha256
        safetensors = $structure
    }
}

function Get-HuggingFaceToken {
    foreach ($name in @('HF_TOKEN', 'HUGGING_FACE_HUB_TOKEN')) {
        $value = [Environment]::GetEnvironmentVariable($name)
        if (-not [string]::IsNullOrWhiteSpace($value)) {
            return $value
        }
    }
    return $null
}

function Invoke-ResumableDownload {
    param(
        [Parameter(Mandatory = $true)]$Spec,
        [Parameter(Mandatory = $true)][string]$Token
    )

    [void](New-Item -ItemType Directory -Path (Split-Path -Parent $Spec.stage_path) -Force)
    if (Test-Path -LiteralPath $Spec.stage_path -PathType Leaf) {
        $existing = Get-Item -LiteralPath $Spec.stage_path
        if ([int64]$existing.Length -ne [int64]$Spec.bytes) {
            throw "Existing staged file has the wrong size; quarantine it manually: $($Spec.stage_path)"
        }
        if ((Get-FileSha256 -Path $Spec.stage_path) -ne $Spec.sha256) {
            throw "Existing staged file has the wrong SHA-256; quarantine it manually: $($Spec.stage_path)"
        }
        Write-Host "Already staged and verified: $($Spec.filename)"
        return
    }

    $partialPath = "$($Spec.stage_path).partial"
    if (Test-Path -LiteralPath $partialPath) {
        $partialLength = (Get-Item -LiteralPath $partialPath).Length
        if ([int64]$partialLength -gt [int64]$Spec.bytes) {
            throw "Partial download is larger than expected; quarantine it manually: $partialPath"
        }
        if ([int64]$partialLength -eq [int64]$Spec.bytes) {
            if ((Get-FileSha256 -Path $partialPath) -ne $Spec.sha256) {
                throw "Completed partial download has the wrong SHA-256; quarantine it manually: $partialPath"
            }
            Move-Item -LiteralPath $partialPath -Destination $Spec.stage_path
            return
        }
    }

    Add-Type -AssemblyName System.Net.Http
    $lastError = $null
    for ($attempt = 1; $attempt -le 3; $attempt += 1) {
        $handler = [System.Net.Http.HttpClientHandler]::new()
        $handler.AllowAutoRedirect = $true
        $client = [System.Net.Http.HttpClient]::new($handler)
        $client.Timeout = [System.Threading.Timeout]::InfiniteTimeSpan
        $request = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::Get, $Spec.url)
        $request.Headers.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer', $Token)
        $request.Headers.UserAgent.ParseAdd('RuinedFooocus-model-vault/1.0')
        $response = $null
        $input = $null
        $output = $null
        try {
            $resumeAt = [int64]0
            if (Test-Path -LiteralPath $partialPath) {
                $resumeAt = (Get-Item -LiteralPath $partialPath).Length
                if ($resumeAt -gt 0) {
                    $request.Headers.Range = [System.Net.Http.Headers.RangeHeaderValue]::new($resumeAt, $null)
                }
            }

            Write-Host "Downloading $($Spec.filename) (attempt $attempt of 3, resume byte $resumeAt)..."
            $response = $client.SendAsync(
                $request,
                [System.Net.Http.HttpCompletionOption]::ResponseHeadersRead
            ).GetAwaiter().GetResult()
            if (-not $response.IsSuccessStatusCode) {
                throw "HTTP $([int]$response.StatusCode) $($response.ReasonPhrase). Confirm model access and HF_TOKEN."
            }

            $append = $resumeAt -gt 0 -and [int]$response.StatusCode -eq 206
            if (-not $append) {
                $resumeAt = 0
            }
            $fileMode = if ($append) { [System.IO.FileMode]::Append } else { [System.IO.FileMode]::Create }
            $input = $response.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
            $output = [System.IO.FileStream]::new(
                $partialPath,
                $fileMode,
                [System.IO.FileAccess]::Write,
                [System.IO.FileShare]::None,
                8388608,
                [System.IO.FileOptions]::SequentialScan
            )
            $buffer = New-Object byte[] 8388608
            $written = [int64]$resumeAt
            while (($read = $input.Read($buffer, 0, $buffer.Length)) -gt 0) {
                $output.Write($buffer, 0, $read)
                $written += $read
                $percent = [math]::Min(100, [math]::Floor(($written * 100.0) / [int64]$Spec.bytes))
                Write-Progress -Activity "Downloading $($Spec.filename)" -Status "$written / $($Spec.bytes) bytes" -PercentComplete $percent
            }
            $output.Flush()
            Write-Progress -Activity "Downloading $($Spec.filename)" -Completed
            if ($written -ne [int64]$Spec.bytes) {
                throw "Download ended at $written bytes; expected $($Spec.bytes)."
            }
            if ((Get-FileSha256 -Path $partialPath) -ne $Spec.sha256) {
                throw "Downloaded SHA-256 does not match the pinned manifest for $($Spec.filename)."
            }
            Move-Item -LiteralPath $partialPath -Destination $Spec.stage_path
            return
        }
        catch {
            $lastError = $_
            if ($attempt -lt 3) {
                Start-Sleep -Seconds ([math]::Pow(2, $attempt))
            }
        }
        finally {
            if ($null -ne $output) { $output.Dispose() }
            if ($null -ne $input) { $input.Dispose() }
            if ($null -ne $response) { $response.Dispose() }
            $request.Dispose()
            $client.Dispose()
            $handler.Dispose()
        }
    }
    throw $lastError
}

function Get-DefenderScanner {
    $candidates = @()
    $platformRoot = Join-Path $env:ProgramData 'Microsoft\Windows Defender\Platform'
    if (Test-Path -LiteralPath $platformRoot) {
        $candidates += Get-ChildItem -LiteralPath $platformRoot -Directory -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending |
            ForEach-Object { Join-Path $_.FullName 'MpCmdRun.exe' }
    }
    $candidates += Join-Path $env:ProgramFiles 'Windows Defender\MpCmdRun.exe'
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate -PathType Leaf) {
            return $candidate
        }
    }
    throw 'Microsoft Defender MpCmdRun.exe was not found.'
}

function Invoke-DefenderScan {
    param(
        [Parameter(Mandatory = $true)][string]$Scanner,
        [Parameter(Mandatory = $true)][string]$Path
    )

    Write-Host "Scanning with Microsoft Defender: $Path"
    $scanOutput = & $Scanner -Scan -ScanType 3 -File $Path 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        $summary = ($scanOutput | Select-Object -Last 8) -join [Environment]::NewLine
        throw "Defender scan failed for $Path with exit code $exitCode.`n$summary"
    }
    return $exitCode
}

function Invoke-Verification {
    param(
        [Parameter(Mandatory = $true)]$Specs,
        [Parameter(Mandatory = $true)][bool]$LicenseAccepted
    )

    $scanner = Get-DefenderScanner
    $defender = Get-MpComputerStatus
    if (-not $defender.AntivirusEnabled -or -not $defender.RealTimeProtectionEnabled) {
        throw 'Microsoft Defender antivirus and real-time protection must be enabled.'
    }

    $artifacts = @()
    foreach ($spec in $Specs) {
        $result = Test-Artifact -Spec $spec
        $exitCode = Invoke-DefenderScan -Scanner $scanner -Path $spec.stage_path
        $artifacts += [ordered]@{
            role = $result.role
            filename = $result.filename
            revision = $spec.revision
            source_url = $spec.url
            path = $result.path
            bytes = $result.bytes
            sha256 = $result.sha256
            safetensors = $result.safetensors
            defender_exit_code = $exitCode
            scanned_at = (Get-Date).ToUniversalTime().ToString('o')
        }
    }

    $report = [ordered]@{
        schema_version = 1
        verified_at = (Get-Date).ToUniversalTime().ToString('o')
        model = 'FLUX.2-dev-NVFP4-mixed'
        license = [ordered]@{
            id = 'flux-dev-non-commercial-license'
            url = 'https://huggingface.co/black-forest-labs/FLUX.2-dev-NVFP4'
            accepted_by_user = $LicenseAccepted
        }
        defender = [ordered]@{
            scanner = $scanner
            scanner_sha256 = Get-FileSha256 -Path $scanner
            engine_version = [string]$defender.AMEngineVersion
            signature_version = [string]$defender.AntivirusSignatureVersion
            signature_updated = $defender.AntivirusSignatureLastUpdated.ToUniversalTime().ToString('o')
        }
        artifacts = $artifacts
    }
    Write-JsonAtomically -Value $report -Path $verificationPath
    Write-Host "Verification receipt: $verificationPath"
    return $report
}

function Test-IsAdministrator {
    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [System.Security.Principal.WindowsPrincipal]::new($identity)
    return $principal.IsInRole([System.Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Assert-ProtectedApprovedRoot {
    if (-not (Test-Path -LiteralPath $approvedRootFull -PathType Container)) {
        throw "Approved root does not exist. Initialize its protected ACL before promotion: $approvedRootFull"
    }
    $acl = Get-Acl -LiteralPath $approvedRootFull
    if (-not $acl.AreAccessRulesProtected) {
        throw "Approved root inheritance is not protected: $approvedRootFull"
    }

    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
    $runtimeSids = [System.Collections.Generic.HashSet[string]]::new(
        [System.StringComparer]::OrdinalIgnoreCase
    )
    [void]$runtimeSids.Add($identity.User.Value)
    foreach ($group in $identity.Groups) {
        $sid = $group.Value
        if ($sid -notin @('S-1-5-18', 'S-1-5-32-544')) {
            [void]$runtimeSids.Add($sid)
        }
    }
    $readAndExecute = [System.Security.AccessControl.FileSystemRights]::ReadAndExecute
    $runtimeReadGranted = $false

    foreach ($rule in $acl.Access) {
        try {
            $ruleSid = $rule.IdentityReference.Translate(
                [System.Security.Principal.SecurityIdentifier]
            ).Value
        }
        catch {
            $ruleSid = $null
        }
        if ($null -ne $ruleSid -and $runtimeSids.Contains($ruleSid)) {
            $coversReadAndExecute = (
                ($rule.FileSystemRights -band $readAndExecute) -eq $readAndExecute
            )
            if (
                $coversReadAndExecute -and
                $rule.AccessControlType -eq [System.Security.AccessControl.AccessControlType]::Deny
            ) {
                throw "Approved root denies read/execute access to the runtime identity '$($rule.IdentityReference)'."
            }
            if (
                $coversReadAndExecute -and
                $rule.AccessControlType -eq [System.Security.AccessControl.AccessControlType]::Allow
            ) {
                $runtimeReadGranted = $true
            }
        }

        if ($rule.AccessControlType -ne [System.Security.AccessControl.AccessControlType]::Allow) {
            continue
        }
        $ruleIdentity = [string]$rule.IdentityReference
        if ($ruleIdentity -match '^(NT AUTHORITY\\SYSTEM|BUILTIN\\Administrators)$') {
            continue
        }
        $writeRights = [System.Security.AccessControl.FileSystemRights]::WriteData -bor
            [System.Security.AccessControl.FileSystemRights]::AppendData -bor
            [System.Security.AccessControl.FileSystemRights]::WriteExtendedAttributes -bor
            [System.Security.AccessControl.FileSystemRights]::WriteAttributes -bor
            [System.Security.AccessControl.FileSystemRights]::Delete -bor
            [System.Security.AccessControl.FileSystemRights]::DeleteSubdirectoriesAndFiles -bor
            [System.Security.AccessControl.FileSystemRights]::ChangePermissions -bor
            [System.Security.AccessControl.FileSystemRights]::TakeOwnership
        if (($rule.FileSystemRights -band $writeRights) -ne 0) {
            throw "Approved root grants write access to '$ruleIdentity'; refusing promotion."
        }
    }
    if (-not $runtimeReadGranted) {
        throw 'Approved root does not grant read/execute access to the normal runtime identity.'
    }
}

function Assert-VerifiedForPromotion {
    param([Parameter(Mandatory = $true)]$Specs)

    if (-not (Test-Path -LiteralPath $verificationPath -PathType Leaf)) {
        throw "Verification receipt is missing: $verificationPath"
    }
    $report = Get-Content -LiteralPath $verificationPath -Raw | ConvertFrom-Json
    if (-not [bool]$report.license.accepted_by_user) {
        throw 'Verification receipt does not contain explicit FLUX dev license acceptance.'
    }
    foreach ($spec in $Specs) {
        $current = Test-Artifact -Spec $spec
        $receipt = @($report.artifacts | Where-Object filename -eq $spec.filename)
        if ($receipt.Count -ne 1) {
            throw "Verification receipt does not contain exactly one record for $($spec.filename)."
        }
        if (
            [string]$receipt[0].sha256 -ne $current.sha256 -or
            [int64]$receipt[0].bytes -ne [int64]$current.bytes -or
            [int]$receipt[0].defender_exit_code -ne 0
        ) {
            throw "Verification receipt no longer matches $($spec.filename)."
        }
    }
}

function Invoke-Promotion {
    param([Parameter(Mandatory = $true)]$Specs)

    if (-not (Test-IsAdministrator)) {
        throw 'Promotion requires an elevated PowerShell session (Run as administrator).'
    }
    Assert-ProtectedApprovedRoot
    Assert-VerifiedForPromotion -Specs $Specs

    $promoted = @()
    foreach ($spec in $Specs) {
        $destinationDirectory = Split-Path -Parent $spec.destination_path
        Assert-ContainedPath -Path $destinationDirectory -Root $approvedRootFull
        [void](New-Item -ItemType Directory -Path $destinationDirectory -Force)

        $action = 'promoted'
        if (Test-Path -LiteralPath $spec.destination_path -PathType Leaf) {
            $destination = Get-Item -LiteralPath $spec.destination_path
            if (
                [int64]$destination.Length -ne [int64]$spec.bytes -or
                (Get-FileSha256 -Path $spec.destination_path) -ne $spec.sha256
            ) {
                throw "Approved destination exists with different content: $($spec.destination_path)"
            }
            $action = 'already_present'
        }
        else {
            $temporary = "$($spec.destination_path).$([Guid]::NewGuid().ToString('N')).partial"
            try {
                Copy-Item -LiteralPath $spec.stage_path -Destination $temporary
                if (
                    (Get-Item -LiteralPath $temporary).Length -ne [int64]$spec.bytes -or
                    (Get-FileSha256 -Path $temporary) -ne $spec.sha256
                ) {
                    throw "Post-copy validation failed for $($spec.filename)."
                }
                [void](Test-SafetensorsStructure -Path $temporary)
                Move-Item -LiteralPath $temporary -Destination $spec.destination_path
            }
            finally {
                if (Test-Path -LiteralPath $temporary) {
                    Remove-Item -LiteralPath $temporary -Force
                }
            }
        }

        $approvedFile = Get-Item -LiteralPath $spec.destination_path
        $approvedFile.IsReadOnly = $true
        $acl = Get-Acl -LiteralPath $spec.destination_path
        $system = [System.Security.Principal.NTAccount]::new('NT AUTHORITY', 'SYSTEM')
        $acl.SetOwner($system)
        Set-Acl -LiteralPath $spec.destination_path -AclObject $acl

        $promoted += [ordered]@{
            role = $spec.role
            filename = $spec.filename
            source = $spec.stage_path
            destination = $spec.destination_path
            bytes = [int64]$spec.bytes
            sha256 = $spec.sha256
            action = $action
            read_only = (Get-Item -LiteralPath $spec.destination_path).IsReadOnly
            owner = (Get-Acl -LiteralPath $spec.destination_path).Owner
        }
    }

    $receipt = [ordered]@{
        schema_version = 1
        promoted_at = (Get-Date).ToUniversalTime().ToString('o')
        model = 'FLUX.2-dev-NVFP4-mixed'
        approved_root = $approvedRootFull
        verification_receipt = $verificationPath
        verification_receipt_sha256 = Get-FileSha256 -Path $verificationPath
        artifacts = $promoted
        staging_retained = $true
    }
    Write-JsonAtomically -Value $receipt -Path $promotionReceiptPath
    Write-Host "Promotion receipt: $promotionReceiptPath"
}

Assert-SafeRoot -Path $stagingRootFull -Name 'StagingRoot'
Assert-SafeRoot -Path $approvedRootFull -Name 'ApprovedRoot'
if (
    $approvedRootFull.StartsWith("$stagingRootFull\", [System.StringComparison]::OrdinalIgnoreCase) -or
    $stagingRootFull.StartsWith("$approvedRootFull\", [System.StringComparison]::OrdinalIgnoreCase)
) {
    throw 'StagingRoot and ApprovedRoot must not contain one another.'
}
$specs = @(Get-ArtifactSpecs)

switch ($Action) {
    'Status' {
        $specs | ForEach-Object {
            $stage = Get-Item -LiteralPath $_.stage_path -ErrorAction SilentlyContinue
            $approved = Get-Item -LiteralPath $_.destination_path -ErrorAction SilentlyContinue
            [pscustomobject][ordered]@{
                role = $_.role
                filename = $_.filename
                staged = $null -ne $stage
                staged_bytes = if ($null -ne $stage) { $stage.Length } else { $null }
                approved = $null -ne $approved
                approved_bytes = if ($null -ne $approved) { $approved.Length } else { $null }
            }
        } | Format-Table -AutoSize
    }
    'Stage' {
        if (-not $AcceptFluxDevLicense) {
            throw 'Review and accept the FLUX dev non-commercial license, then rerun with -AcceptFluxDevLicense.'
        }
        $token = Get-HuggingFaceToken
        if ([string]::IsNullOrWhiteSpace($token)) {
            throw 'Set HF_TOKEN (or HUGGING_FACE_HUB_TOKEN) after accepting gated model access.'
        }
        foreach ($spec in $specs) {
            Invoke-ResumableDownload -Spec $spec -Token $token
        }
        [void](Invoke-Verification -Specs $specs -LicenseAccepted $true)
    }
    'Verify' {
        [void](Invoke-Verification -Specs $specs -LicenseAccepted ([bool]$AcceptFluxDevLicense))
    }
    'Promote' {
        Invoke-Promotion -Specs $specs
    }
}
