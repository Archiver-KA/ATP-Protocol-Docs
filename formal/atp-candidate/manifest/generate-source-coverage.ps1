[CmdletBinding()]
param(
    [switch]$Verify
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$manifestDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$catalogPath = Join-Path $manifestDir "property-catalog.yaml"
$outputPath = Join-Path $manifestDir "source-coverage.csv"
$catalog = Get-Content -Raw -LiteralPath $catalogPath

$rowPattern = '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
$rows = [System.Collections.Generic.List[object]]::new()
foreach ($match in [regex]::Matches($catalog, $rowPattern)) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    $footprint = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    $targets = [regex]::Match($body, 'targets: \[(?<values>[^\]]*)\]')
    $status = [regex]::Match($body, 'status: (?<value>[A-Z_]+)\s*$')
    if (-not $footprint.Success -or -not $targets.Success -or -not $status.Success) {
        throw "Cannot parse coverage fields for $id"
    }

    $targetText = (($targets.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ }) -join ';'
    foreach ($path in (($footprint.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })) {
        $rows.Add([pscustomobject][ordered]@{
            property_id = $id
            source_path = $path
            proof_targets = $targetText
            claim_status = $status.Groups['value'].Value
            anchor_status = 'PATH_BOUND_FUNCTION_ANCHOR_OPEN'
        })
    }
}

if (@($rows.property_id | Sort-Object -Unique).Count -ne 83) {
    throw "Source coverage does not contain all 83 property IDs"
}
if ($rows.Count -ne 403) {
    throw "Source coverage must contain the exact repaired 403 catalog footprint pairs"
}

$sortedRows = @($rows | Sort-Object property_id, source_path)
if ($Verify) {
    if (!(Test-Path -LiteralPath $outputPath -PathType Leaf)) {
        throw "Source coverage output is missing: $outputPath"
    }
    $recorded = @(Import-Csv -LiteralPath $outputPath)
    if (($sortedRows | ConvertTo-Json -Depth 4 -Compress) -ne
        ($recorded | ConvertTo-Json -Depth 4 -Compress)) {
        throw 'source-coverage.csv is stale; regenerate without -Verify'
    }
} else {
    $sortedRows | Export-Csv -NoTypeInformation -Encoding utf8 -LiteralPath $outputPath
}
Write-Output "SOURCE_COVERAGE_OK verify=$($Verify.ToString().ToLowerInvariant()) claims=83 rows=403 output=$outputPath"
