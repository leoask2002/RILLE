[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Stage,
    [Parameter(Mandatory)][string]$DrivePython,
    [Parameter(Mandatory)][string]$GuardPython,
    [Parameter(Mandatory)][string]$SharedGpuSlot,
    [Parameter(Mandatory)][string]$RunOutput,
    [ValidateSet('demo', 'cohort')][string]$Arm = 'demo'
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false

$stagePath = (Resolve-Path -LiteralPath $Stage).ProviderPath
if (-not (Test-Path -LiteralPath (Join-Path $stagePath 'workstation') -PathType Container)) {
    throw 'Prepare the frozen stage before launching the renderer.'
}
$drive = (Resolve-Path -LiteralPath $DrivePython).ProviderPath
$guard = (Resolve-Path -LiteralPath $GuardPython).ProviderPath
$slot = (Resolve-Path -LiteralPath $SharedGpuSlot).ProviderPath
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../src')).ProviderPath
$output = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($RunOutput)
if ([IO.Path]::GetPathRoot($stagePath) -ne [IO.Path]::GetPathRoot($output)) {
    throw 'RunOutput and Stage must use the same drive so the disk guard monitors the renderer volume.'
}
$outputDirectory = New-Item -ItemType Directory -Path $output
$preflight = Join-Path $outputDirectory.FullName 'preflight.jsonl'
$owner = Join-Path $outputDirectory.FullName 'owner'
$runner = Join-Path $PSScriptRoot 'run_closed_loop.py'

$originalPath = $env:PYTHONPATH
$originalCuda = $env:CUDA_VISIBLE_DEVICES
$lease = $null
try {
    try {
        $lease = [IO.File]::Open($slot, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::None)
    } catch [IO.IOException] {
        $reason = 'The configured shared GPU slot could not be acquired.'
        Set-Content -LiteralPath (Join-Path $output 'lease-refusal.txt') -Value $reason
        Write-Warning $reason
        exit 125
    }
    $env:PYTHONPATH = $source
    $env:CUDA_VISIBLE_DEVICES = '0'
    & $guard -s -B -m rille.scaling.rss_gpu_preflight $preflight --seconds 60
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $guard -s -B -m rille.scaling.rss_rollout_guard --gpu --timeout 700 --output $owner `
        -- $drive -I -B $runner render --stage $stagePath --arm $Arm
    exit $LASTEXITCODE
} finally {
    if ($null -ne $lease) { $lease.Dispose() }
    $env:PYTHONPATH = $originalPath
    $env:CUDA_VISIBLE_DEVICES = $originalCuda
}
