[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$reviewDir = $PSScriptRoot
$manifestDir = (Resolve-Path (Join-Path $reviewDir '..\..')).Path
$repo = (Resolve-Path (Join-Path $manifestDir '..\..\..')).Path
$v1 = Join-Path $manifestDir 'semantic-footprint-repair\v1'
$audit = Join-Path $manifestDir 'semantic-footprint-repair\v1-audit'

$catalogPath = Join-Path $manifestDir 'property-catalog.yaml'
$previewPath = Join-Path $v1 'property-catalog.repaired.preview.yaml'
$sourceMapPath = Join-Path $manifestDir 'source-map.csv'
$coveragePath = Join-Path $manifestDir 'source-coverage.csv'
$completenessPath = Join-Path $manifestDir 'source-map-completeness.csv'
$worklistPath = Join-Path $v1 'source-map-repair-worklist.csv'
$proposalPath = Join-Path $v1 'repair-proposal.json'
$auditReportPath = Join-Path $audit 'INDEPENDENT_AUDIT.md'

function Require([bool]$condition, [string]$message) {
    if (!$condition) { throw "SEMANTIC_FOOTPRINT_REPAIR_V1_APPLIED_INVALID: $message" }
}

function Hash([string]$path) {
    Require (Test-Path -LiteralPath $path -PathType Leaf) "missing artifact: $path"
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
}

$expectedHashes = [ordered]@{
    $previewPath = '646b5151cd8de18c11ea32196d2e6325b3203ae48da93c32f78349d2238963af'
    $catalogPath = '646b5151cd8de18c11ea32196d2e6325b3203ae48da93c32f78349d2238963af'
    $sourceMapPath = '1fada91f94d5428ff61d7987dfc875b13313b7579d63d84fb14995d1afb1c2bb'
    $coveragePath = 'ac792977bba7706e1ee12fce7cecd610abcab1486e1b3b1641ff8d1b3ce30195'
    $completenessPath = 'e03715d21cb84b07df766d96e0499a1351ebe2d7baea2fa8633f43bb3e84ff0e'
    $worklistPath = '8e0b2e3d885c192af5655e6905578cf6396b7cb7cfd8b190f150ada968824d1a'
    $proposalPath = '5ba39623fd7e179c591ea55900e176ea3b29b364f482b49f8c97a9b8481b272a'
    $auditReportPath = '4db780c6a518674d70fb8427d8e6f06ab5734f722590559bc6b29e35d116fd90'
}
foreach ($path in $expectedHashes.Keys) {
    Require ((Hash $path) -ceq $expectedHashes[$path]) "artifact hash drift: $path"
}
$catalogBytes = [System.IO.File]::ReadAllBytes($catalogPath)
$previewBytes = [System.IO.File]::ReadAllBytes($previewPath)
Require (
    $catalogBytes.Length -eq $previewBytes.Length -and
    (Hash $catalogPath) -ceq (Hash $previewPath)
) 'shared catalog is not byte-exact audited preview'

$catalogText = [System.IO.File]::ReadAllText($catalogPath)
$catalogRows = @([regex]::Matches(
        $catalogText,
        '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
    ))
Require ($catalogRows.Count -eq 83) 'catalog must contain exactly 83 rows'
$catalogPairs = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)
foreach ($match in $catalogRows) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    Require ($body -match 'status: OPEN\s*$') "full claim promoted: $id"
    Require ($body -match 'artifact_hashes: \[\]') "claim evidence changed: $id"
    $fp = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    Require $fp.Success "cannot parse footprint: $id"
    foreach ($path in @($fp.Groups['values'].Value.Split(',') | ForEach-Object { $_.Trim() })) {
        Require (![string]::IsNullOrWhiteSpace($path)) "empty footprint path: $id"
        Require (Test-Path -LiteralPath (Join-Path $repo $path) -PathType Leaf) (
            "missing footprint source: $id -> $path"
        )
        Require ($catalogPairs.Add("$id|$path")) "duplicate catalog pair: $id|$path"
    }
}
Require ($catalogPairs.Count -eq 403) 'catalog pair count must be exactly 403'

$sourceMap = @(Import-Csv -LiteralPath $sourceMapPath)
$coverage = @(Import-Csv -LiteralPath $coveragePath)
$completeness = @(Import-Csv -LiteralPath $completenessPath)
Require ($sourceMap.Count -eq 403) 'source map row count must be exactly 403'
Require ($coverage.Count -eq 403) 'coverage row count must be exactly 403'
Require ($completeness.Count -eq 83) 'completeness index must contain exactly 83 claims'

$mapPairs = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
$totalTokens = 0
foreach ($row in $sourceMap) {
    $key = "$($row.property_id)|$($row.source_path)"
    Require ($mapPairs.Add($key)) "duplicate source-map pair: $key"
    Require ($catalogPairs.Contains($key)) "source-map pair outside catalog: $key"
    Require ($row.status -ceq 'OPEN') "source-map full gate promoted: $key"
    Require ($row.proof_lane -ceq 'SOURCE_LINK_ONLY') "source-map lane promoted: $key"
    $tokens = @($row.functions_or_storage.Split(';') | Where-Object { $_ })
    $totalTokens += $tokens.Count
}
Require ($mapPairs.SetEquals($catalogPairs)) 'source map differs from repaired catalog pairs'
Require ($totalTokens -eq 3251) "source anchor token count drift: $totalTokens"

$coveragePairs = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
foreach ($row in $coverage) {
    Require ($row.claim_status -ceq 'OPEN') "coverage full gate promoted: $($row.property_id)"
    [void]$coveragePairs.Add("$($row.property_id)|$($row.source_path)")
}
Require ($coveragePairs.SetEquals($catalogPairs)) 'coverage differs from repaired catalog pairs'

$work = @(Import-Csv -LiteralPath $worklistPath)
$adds = @($work | Where-Object operation -ceq 'ADD')
$removes = @($work | Where-Object operation -ceq 'REMOVE')
Require ($work.Count -eq 204 -and $adds.Count -eq 203 -and $removes.Count -eq 1) (
    'worklist must contain exactly 203 additions and one removal'
)
foreach ($row in $adds) {
    Require ($mapPairs.Contains("$($row.property_id)|$($row.path)")) (
        "reviewed addition not applied: $($row.property_id)|$($row.path)"
    )
}
Require (
    $removes[0].property_id -ceq 'CAEM-PAY-07' -and
    $removes[0].path -ceq 'src/libraries/ATPConstants.sol' -and
    !$mapPairs.Contains('CAEM-PAY-07|src/libraries/ATPConstants.sol')
) 'sole reviewed PAY-07 removal was not applied exactly'

$proposal = Get-Content -Raw -LiteralPath $proposalPath | ConvertFrom-Json
Require ([int]$proposal.claim_count -eq 83 -and [int]$proposal.changed_claim_count -eq 53) (
    'proposal claim counters drifted'
)
Require ([int]$proposal.addition_count -eq 203 -and [int]$proposal.removal_count -eq 1) (
    'proposal operation counters drifted'
)
Require ($catalogText -match 'id: CAEM-C4,.*status: OPEN') 'C4 must remain OPEN'
Require ($catalogText -match 'id: CAEM-L1,.*status: OPEN') 'L1 must remain OPEN'
Require ((Get-Content -Raw -LiteralPath $auditReportPath) -match 'Verdict: PASS') (
    'independent pre-application audit verdict missing'
)

Write-Output (
    'SEMANTIC_FOOTPRINT_REPAIR_V1_APPLIED_OK claims=83 changed=53 additions=203 ' +
    'removals=1 pairs=403 anchors=3251 statuses=OPEN ' +
    'independent_semantic_reproduction=OPEN'
)
