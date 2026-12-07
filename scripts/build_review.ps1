param(
    [Parameter(Mandatory = $true)][string]$NodeExecutable,
    [Parameter(Mandatory = $true)][string]$NodeModules,
    [string]$OutputFile
)
$ErrorActionPreference = 'Stop'
$researchProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
if (-not (Test-Path -LiteralPath $NodeExecutable -PathType Leaf)) { throw 'Bundled Node executable not found.' }
if (-not (Test-Path -LiteralPath $NodeModules -PathType Container)) { throw 'Bundled node_modules not found.' }
if (-not $OutputFile) { $OutputFile = Join-Path $researchProjectRoot 'outputs\review\agency-review.xlsx' }
$researchBuildTemp = Join-Path $env:TEMP ('agency-review-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $researchBuildTemp | Out-Null
New-Item -ItemType Junction -Path (Join-Path $researchBuildTemp 'node_modules') -Target $NodeModules | Out-Null
$researchEntry = Join-Path $researchBuildTemp 'build_review.mjs'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'build_review.mjs') -Destination $researchEntry
& $NodeExecutable $researchEntry $researchProjectRoot $OutputFile
if ($LASTEXITCODE -ne 0) { throw "Workbook generation failed with exit code $LASTEXITCODE" }
