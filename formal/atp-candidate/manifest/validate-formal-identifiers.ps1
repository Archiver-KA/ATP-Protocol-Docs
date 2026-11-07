[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$manifestDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$candidateRoot = (Resolve-Path (Join-Path $manifestDir '..')).Path
$repoRoot = (Resolve-Path (Join-Path $candidateRoot '..\..')).Path
$catalog = Get-Content -Raw -LiteralPath (Join-Path $manifestDir 'property-catalog.yaml')
$ledger = Get-Content -Raw -LiteralPath (Join-Path $manifestDir 'assumptions.yaml')
$claimIds = @([regex]::Matches($catalog, '(?m)^\s*- \{id:\s*(?<id>CAEM-[A-Z0-9-]+),') |
    ForEach-Object { $_.Groups['id'].Value } | Sort-Object -Unique)
$assumptionIds = @([regex]::Matches($ledger, '(?m)^\s*- id:\s*(?<id>ASM-[A-Z0-9-]+)') |
    ForEach-Object { $_.Groups['id'].Value } | Sort-Object -Unique)

$files = [System.Collections.Generic.List[System.IO.FileInfo]]::new()
foreach ($relativeHarnessRoot in @('tests/formal', 'tests/formal-peripheral')) {
    $absoluteRoot = Join-Path $repoRoot ($relativeHarnessRoot -replace '/', '\')
    if (Test-Path -LiteralPath $absoluteRoot) {
        Get-ChildItem -LiteralPath $absoluteRoot -Recurse -File -Filter '*.sol' |
            ForEach-Object { $files.Add($_) }
    }
}
Get-ChildItem -LiteralPath $candidateRoot -Recurse -File -Filter 'claim-map.csv' |
    ForEach-Object { $files.Add($_) }

$unknownClaims = [System.Collections.Generic.List[string]]::new()
$unknownAssumptions = [System.Collections.Generic.List[string]]::new()
$seenClaims = [System.Collections.Generic.HashSet[string]]::new()
$seenAssumptions = [System.Collections.Generic.HashSet[string]]::new()
foreach ($file in @($files | Sort-Object FullName -Unique)) {
    $text = Get-Content -Raw -LiteralPath $file.FullName
    foreach ($match in [regex]::Matches($text, 'CAEM-[A-Z0-9-]+')) {
        $id = $match.Value
        [void]$seenClaims.Add($id)
        if ($id -notin $claimIds) { $unknownClaims.Add("$id in $($file.FullName)") }
    }
    foreach ($match in [regex]::Matches($text, 'ASM-[A-Z0-9-]+')) {
        $id = $match.Value
        [void]$seenAssumptions.Add($id)
        if ($id -notin $assumptionIds) {
            $unknownAssumptions.Add("$id in $($file.FullName)")
        }
    }
}

$errors = @($unknownClaims + $unknownAssumptions)
if ($errors.Count -ne 0) {
    $errors | Sort-Object -Unique | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output "FORMAL_IDENTIFIERS_OK files=$(@($files | Sort-Object FullName -Unique).Count) claims=$($seenClaims.Count) assumptions=$($seenAssumptions.Count) ledger_claims=$($claimIds.Count) ledger_assumptions=$($assumptionIds.Count)"
