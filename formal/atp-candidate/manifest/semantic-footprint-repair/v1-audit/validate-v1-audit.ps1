[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$auditDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repairDir = Split-Path -Parent $auditDir
$v1Dir = Join-Path $repairDir 'v1'
$manifestDir = Split-Path -Parent $repairDir
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $manifestDir '..\..\..')).Path
$baselineDir = Join-Path $manifestDir 'semantic-footprint-review'

$proposalPath = Join-Path $v1Dir 'repair-proposal.json'
$previewPath = Join-Path $v1Dir 'property-catalog.repaired.preview.yaml'
$patchPlanPath = Join-Path $v1Dir 'catalog-footprint-patch-plan.json'
$worklistPath = Join-Path $v1Dir 'source-map-repair-worklist.csv'
$v1ValidatorPath = Join-Path $v1Dir 'validate-repair.ps1'
$baselinePath = Join-Path $baselineDir 'semantic-footprint-review.json'
$catalogPath = Join-Path $manifestDir 'property-catalog.yaml'
$assumptionsPath = Join-Path $manifestDir 'assumptions.yaml'
$sourceMapPath = Join-Path $manifestDir 'source-map.csv'
$sourceManifestPath = Join-Path $manifestDir 'candidate-source-manifest.sha256'
$criticalReviewPath = Join-Path $auditDir 'critical-addition-review.csv'
$inheritedReviewPath = Join-Path $auditDir 'inherited-addition-review.csv'
$reportPath = Join-Path $auditDir 'INDEPENDENT_AUDIT.md'
$checksumsPath = Join-Path $auditDir 'audit-artifacts.sha256'

$errors = [System.Collections.Generic.List[string]]::new()
function Add-Error([string]$Message) { $script:errors.Add($Message) }
function Get-Sha([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}
function Get-TextSha([string]$Text) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($Text)
        return ([System.BitConverter]::ToString($sha.ComputeHash($bytes)) -replace '-', '').ToLowerInvariant()
    } finally { $sha.Dispose() }
}
function Strings([object]$Value) {
    if ($null -eq $Value) { return ,([string[]]@()) }
    return ,([string[]]@($Value | ForEach-Object { [string]$_ }))
}
function Assert-Exact([string[]]$Actual, [string[]]$Expected, [string]$Label) {
    if (($Actual -join "`n") -cne ($Expected -join "`n")) {
        Add-Error "$Label mismatch; actual=[$($Actual -join ', ')] expected=[$($Expected -join ', ')]"
    }
}
function Parse-Catalog([string]$Path) {
    $text = Get-Content -Raw -LiteralPath $Path
    $matches = @([regex]::Matches($text, '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'))
    $rows = [ordered]@{}
    foreach ($match in $matches) {
        $id = $match.Groups['id'].Value
        $row = $match.Value
        $fp = [regex]::Match($row, 'source_footprint: \[(?<value>[^\]]*)\]')
        $status = [regex]::Match($row, 'status: (?<value>[A-Z_]+)\}$')
        if (-not $fp.Success -or -not $status.Success) {
            Add-Error "cannot parse catalog row $id in $Path"
            continue
        }
        $paths = @(($fp.Groups['value'].Value -split ',') |
            ForEach-Object { $_.Trim() } | Where-Object { $_ })
        $rows[$id] = [pscustomobject]@{
            row = $row
            normalized = [regex]::Replace($row, 'source_footprint: \[[^\]]*\]', 'source_footprint: []')
            paths = $paths
            status = $status.Groups['value'].Value
        }
    }
    return $rows
}
function Assert-SourceSymbols([string]$RelativePath, [string[]]$Patterns) {
    $absolute = Join-Path $repoRoot ($RelativePath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) {
        Add-Error "semantic source is missing: $RelativePath"
        return
    }
    $text = Get-Content -Raw -LiteralPath $absolute
    foreach ($pattern in $Patterns) {
        if ($text -notmatch $pattern) { Add-Error "$RelativePath lacks expected symbol pattern: $pattern" }
    }
}

$required = @(
    $proposalPath, $previewPath, $patchPlanPath, $worklistPath, $v1ValidatorPath,
    $baselinePath, $catalogPath, $assumptionsPath, $sourceMapPath, $sourceManifestPath,
    $criticalReviewPath, $inheritedReviewPath, $reportPath, $checksumsPath
)
foreach ($path in $required) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { Add-Error "required file missing: $path" }
}
if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

$frozen = [ordered]@{
    $proposalPath = '5ba39623fd7e179c591ea55900e176ea3b29b364f482b49f8c97a9b8481b272a'
    $patchPlanPath = 'fd90d80ec8d8d6f1504d8093888d7367124c9c811d76364f71a52ba8dcff9849'
    $previewPath = '646b5151cd8de18c11ea32196d2e6325b3203ae48da93c32f78349d2238963af'
    $worklistPath = '8e0b2e3d885c192af5655e6905578cf6396b7cb7cfd8b190f150ada968824d1a'
    $v1ValidatorPath = '23944078ef33dc67ea542bbe80f7ed313545573ecc658b98db17d841842ddb00'
    $baselinePath = 'ece57f62381add430ed65c23bb1440917c15c0dc0fd6182423ea3bf523491d3d'
    $catalogPath = 'ddaff35acd0ca09b98ce0fec303ac791018b4f687e1db8282a2745cf0dc3e197'
    $assumptionsPath = '2c67ce243438424d5c96050823dd5657c9a541876d29f794103891532f60cd15'
    $sourceMapPath = '8589a2d56857ef02cf1cc1d1399eaf32d87947d7695dfec31e495497a20fdf00'
    $sourceManifestPath = 'ae1ef27932bb3250e48792e4d766874de60d9027b68aabe1ef0b2c610e580329'
}
foreach ($entry in $frozen.GetEnumerator()) {
    if ((Get-Sha $entry.Key) -cne $entry.Value) { Add-Error "frozen input drift: $($entry.Key)" }
}

$proposal = Get-Content -Raw -LiteralPath $proposalPath | ConvertFrom-Json
$baseline = Get-Content -Raw -LiteralPath $baselinePath | ConvertFrom-Json
$patchPlan = Get-Content -Raw -LiteralPath $patchPlanPath | ConvertFrom-Json
$catalog = Parse-Catalog $catalogPath
$preview = Parse-Catalog $previewPath
$sourceMap = @(Import-Csv -LiteralPath $sourceMapPath)
$worklist = @(Import-Csv -LiteralPath $worklistPath)
$criticalReview = @(Import-Csv -LiteralPath $criticalReviewPath)
$inheritedReview = @(Import-Csv -LiteralPath $inheritedReviewPath)

if ($proposal.schema -cne 'atp-caem-semantic-footprint-repair-proposal-v1') { Add-Error 'proposal schema changed' }
if ($proposal.all_full_claims_status -cne 'OPEN' -or $proposal.independent_review_status -cne 'OPEN') {
    Add-Error 'proposal full-claim or pre-audit reviewer gate is not OPEN'
}
if (@($proposal.claims).Count -ne 83 -or @($baseline.claims).Count -ne 83) { Add-Error 'claim count is not 83' }
if ($catalog.Count -ne 83 -or $preview.Count -ne 83) { Add-Error 'catalog or preview does not contain 83 rows' }
if ($sourceMap.Count -ne 201) { Add-Error 'shared source map is not the frozen 201-pair baseline' }
if (@($sourceMap | ForEach-Object { "$($_.property_id)|$($_.source_path)" } | Sort-Object -Unique).Count -ne 201) {
    Add-Error 'shared source map contains duplicate pairs'
}
if (@($sourceMap | Where-Object status -cne 'OPEN').Count -ne 0) { Add-Error 'shared source-map status promoted' }
if ($patchPlan.schema -cne 'atp-caem-catalog-footprint-patch-plan-v1' -or
    [int]$patchPlan.operation_count -ne 53 -or [int]$patchPlan.addition_count -ne 203 -or
    [int]$patchPlan.removal_count -ne 1 -or [int]$patchPlan.baseline_pair_count -ne 201 -or
    [int]$patchPlan.expected_pair_count_after_catalog_and_anchor_repair -ne 403 -or
    $patchPlan.catalog_apply_status -cne 'NOT_APPLIED_PENDING_INDEPENDENT_REVIEW' -or
    $patchPlan.source_map_apply_status -cne 'NOT_APPLIED_PENDING_203_ADDITION_ANCHORS_AND_1_REMOVAL' -or
    $patchPlan.all_full_claims_status -cne 'OPEN') {
    Add-Error 'patch-plan controls or counts changed'
}

$baselineById = @{}
foreach ($row in $baseline.claims) { $baselineById[[string]$row.property_id] = $row }
$proposalById = @{}
$changed = 0
$additions = 0
$removals = 0
$firstParty = 0
$inherited = 0
$abstractContext = 0
$currentPairs = 0
$proposedPairs = 0
foreach ($row in $proposal.claims) {
    $id = [string]$row.property_id
    if ($proposalById.ContainsKey($id)) { Add-Error "duplicate proposal claim $id"; continue }
    $proposalById[$id] = $row
    if (-not $baselineById.ContainsKey($id)) { Add-Error "proposal claim absent from baseline: $id"; continue }
    if (-not $catalog.Contains($id) -or -not $preview.Contains($id)) { Add-Error "catalog row missing for $id"; continue }
    $base = $baselineById[$id]
    $current = Strings $row.current_declared_paths
    $added = Strings @($row.additions | ForEach-Object path)
    $removed = Strings @($row.removals | ForEach-Object path)
    $proposedPaths = Strings $row.proposed_source_footprint
    Assert-Exact $current (Strings $base.declared_paths) "$id current footprint vs baseline"
    Assert-Exact $added (Strings $base.missing_paths) "$id additions vs frozen semantic gaps"
    Assert-Exact $removed (Strings $base.declared_but_not_required_paths) "$id removals vs frozen semantic review"
    Assert-Exact (Strings $row.assumption_dependencies) (Strings $base.assumption_dependencies) "$id assumptions vs baseline review"
    Assert-Exact $current (Strings $catalog[$id].paths) "$id current footprint vs catalog"
    Assert-Exact $proposedPaths (Strings $preview[$id].paths) "$id proposed footprint vs preview"
    if ($catalog[$id].normalized -cne $preview[$id].normalized) {
        Add-Error "$id preview changed a field other than source_footprint"
    }
    if ($catalog[$id].status -cne 'OPEN' -or $preview[$id].status -cne 'OPEN' -or
        $row.full_claim_status -cne 'OPEN' -or $row.reviewer_status -cne 'OPEN') {
        Add-Error "$id has a promoted claim or reviewer gate"
    }
    $expected = [System.Collections.Generic.List[string]]::new()
    foreach ($path in $current) { if ($path -notin $removed) { $expected.Add($path) } }
    foreach ($path in $added) { $expected.Add($path) }
    Assert-Exact $proposedPaths @($expected) "$id proposed footprint reconstruction"
    if (@($proposedPaths | Sort-Object -Unique).Count -ne $proposedPaths.Count) {
        Add-Error "$id proposed footprint contains duplicates"
    }
    if (($added.Count + $removed.Count) -gt 0) { $changed++ }
    $additions += $added.Count
    $removals += $removed.Count
    $currentPairs += $current.Count
    $proposedPairs += $proposedPaths.Count
    foreach ($addition in $row.additions) {
        $path = [string]$addition.path
        $expectedClass = if ($id -in @('CAEM-C4', 'CAEM-L1')) {
            'ABSTRACT_CONTEXT'
        } elseif ($path.StartsWith('lib/', [System.StringComparison]::Ordinal)) {
            'CONCRETE_INHERITED_LIBRARY'
        } else {
            'CONCRETE_FIRST_PARTY'
        }
        if ([string]$addition.classification -cne $expectedClass) {
            Add-Error "$id|$path classification mismatch"
        }
        switch ($expectedClass) {
            'CONCRETE_FIRST_PARTY' { $firstParty++ }
            'CONCRETE_INHERITED_LIBRARY' { $inherited++ }
            'ABSTRACT_CONTEXT' { $abstractContext++ }
        }
        $absolute = Join-Path $repoRoot ($path -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { Add-Error "$id addition missing: $path" }
    }
}
Assert-Exact @($proposalById.Keys | Sort-Object) @($baselineById.Keys | Sort-Object) 'proposal/baseline claim IDs'
if ($changed -ne 53 -or $additions -ne 203 -or $removals -ne 1 -or
    $firstParty -ne 146 -or $inherited -ne 46 -or $abstractContext -ne 11 -or
    $currentPairs -ne 201 -or $proposedPairs -ne 403) {
    Add-Error "reconstruction counts mismatch changed=$changed add=$additions remove=$removals first=$firstParty inherited=$inherited abstract=$abstractContext pairs=$currentPairs->$proposedPairs"
}

$changedIds = @($proposal.claims | Where-Object { @($_.additions).Count + @($_.removals).Count -gt 0 } |
    ForEach-Object property_id)
$operations = @($patchPlan.operations)
if ($operations.Count -ne 53) { Add-Error 'patch plan must contain exactly 53 operations' }
Assert-Exact (Strings @($operations | ForEach-Object property_id)) (Strings $changedIds) 'patch plan operation IDs'
foreach ($operation in $operations) {
    $id = [string]$operation.property_id
    $proposalRow = $proposalById[$id]
    $oldFragment = 'source_footprint: [' + ((Strings $proposalRow.current_declared_paths) -join ', ') + ']'
    $newFragment = 'source_footprint: [' + ((Strings $proposalRow.proposed_source_footprint) -join ', ') + ']'
    if ($operation.operation -cne 'REPLACE_EXACT_SOURCE_FOOTPRINT_FRAGMENT' -or
        [int]$operation.expected_row_occurrences -ne 1 -or
        $operation.baseline_row_sha256 -cne (Get-TextSha $catalog[$id].row) -or
        $operation.old_fragment -cne $oldFragment -or $operation.new_fragment -cne $newFragment -or
        [int]$operation.expected_pair_delta -ne (@($proposalRow.additions).Count - @($proposalRow.removals).Count) -or
        $operation.full_claim_status -cne 'OPEN') {
        Add-Error "$id patch operation is not the exact reconstructed replacement"
    }
    Assert-Exact (Strings $operation.additions) (Strings @($proposalRow.additions | ForEach-Object path)) "$id patch additions"
    Assert-Exact (Strings $operation.removals) (Strings @($proposalRow.removals | ForEach-Object path)) "$id patch removals"
}

$expectedWorklist = [System.Collections.Generic.List[string]]::new()
foreach ($row in $proposal.claims) {
    $id = [string]$row.property_id
    foreach ($addition in $row.additions) {
        $expectedWorklist.Add("$id|ADD|$($addition.path)|$($addition.classification)|1|OPEN|OPEN")
    }
    foreach ($removal in $row.removals) {
        $expectedWorklist.Add("$id|REMOVE|$($removal.path)|$($removal.classification)|-1|OPEN|OPEN")
    }
}
$actualWorklist = @($worklist | ForEach-Object {
        "$($_.property_id)|$($_.operation)|$($_.path)|$($_.classification)|$($_.pair_delta)|$($_.full_claim_status)|$($_.reviewer_status)"
    })
if ($worklist.Count -ne 204 -or @($actualWorklist | Sort-Object -Unique).Count -ne 204) {
    Add-Error 'source-map worklist must contain 204 unique operations'
}
Assert-Exact (Strings $actualWorklist) (Strings @($expectedWorklist)) 'source-map repair worklist'
for ($index = 0; $index -lt $worklist.Count; $index++) {
    if ([int]$worklist[$index].sequence -ne ($index + 1) -or
        [string]::IsNullOrWhiteSpace([string]$worklist[$index].anchor_requirement)) {
        Add-Error "source-map worklist sequence or anchor requirement invalid at row $($index + 1)"
    }
}

$allRemovals = @($proposal.claims | ForEach-Object {
        $id = $_.property_id
        $_.removals | ForEach-Object { "$id|$($_.path)|$($_.classification)" }
    })
Assert-Exact $allRemovals @('CAEM-PAY-07|src/libraries/ATPConstants.sol|DECLARED_IRRELEVANT_REMOVAL') 'sole removal'
$constantsText = Get-Content -Raw -LiteralPath (Join-Path $repoRoot 'src\libraries\ATPConstants.sol')
if ($constantsText -match '(?i)(SIN_TOTAL_FEE_BPS|STABLECOIN_TOTAL_FEE_BPS|totalFeeBps)') {
    Add-Error 'ATPConstants unexpectedly contains a fee-rate symbol'
}

$criticalIds = @($baseline.claims | Where-Object gap_severity -ceq 'CRITICAL' | ForEach-Object property_id)
if ($criticalIds.Count -ne 19 -or $criticalReview.Count -ne 19) { Add-Error 'critical review does not contain exactly 19 rows' }
Assert-Exact @($criticalReview.property_id | Sort-Object) @($criticalIds | Sort-Object) 'critical review IDs'
$criticalRefs = 0
foreach ($review in $criticalReview) {
    $id = [string]$review.property_id
    $paths = @(([string]$review.added_paths -split ';') | Where-Object { $_ })
    $expectedPaths = Strings @($proposalById[$id].additions | ForEach-Object path)
    Assert-Exact $paths $expectedPaths "$id critical semantic review coverage"
    if ([int]$review.addition_count -ne $paths.Count) { Add-Error "$id critical addition_count mismatch" }
    $expectedVerdict = if ($id -in @('CAEM-C4', 'CAEM-L1')) { 'RELEVANT_CONTEXT_ONLY' } else { 'RELEVANT' }
    if ([string]$review.semantic_verdict -cne $expectedVerdict) { Add-Error "$id critical semantic verdict mismatch" }
    if ([string]::IsNullOrWhiteSpace([string]$review.evidence)) { Add-Error "$id critical evidence is empty" }
    $criticalRefs += $paths.Count
}
if ($criticalRefs -ne 147) { Add-Error "critical addition coverage is $criticalRefs, expected 147" }

$expectedInherited = @($proposal.claims | ForEach-Object {
        $id = $_.property_id
        $_.additions | Where-Object classification -ceq 'CONCRETE_INHERITED_LIBRARY' |
            ForEach-Object { "$id|$($_.path)" }
    })
$reviewedInherited = @($inheritedReview | ForEach-Object { "$($_.property_id)|$($_.source_path)" })
if ($expectedInherited.Count -ne 46 -or $inheritedReview.Count -ne 46) { Add-Error 'inherited review does not contain exactly 46 rows' }
Assert-Exact @($reviewedInherited | Sort-Object) @($expectedInherited | Sort-Object) 'inherited semantic review pairs'
if (@($reviewedInherited | Sort-Object -Unique).Count -ne 46) { Add-Error 'inherited review contains duplicate pairs' }
foreach ($review in $inheritedReview) {
    if ($review.semantic_verdict -cne 'RELEVANT' -or
        [string]::IsNullOrWhiteSpace([string]$review.evidence_symbol_family)) {
        Add-Error "inherited review lacks relevance evidence: $($review.property_id)|$($review.source_path)"
    }
}

foreach ($id in @('CAEM-C4', 'CAEM-L1')) {
    $row = $proposalById[$id]
    if ($row.baseline_adequacy_status -cne 'ABSTRACT_ONLY' -or
        $row.repair_disposition -cne 'ABSTRACT_CONTEXT_EXPANDED_ABSTRACT_PROOF_OPEN' -or
        @($row.additions | Where-Object classification -cne 'ABSTRACT_CONTEXT').Count -ne 0) {
        Add-Error "$id underclaim guard changed"
    }
}

Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/access/AccessControl.sol' @(
    'modifier\s+onlyRole', 'function\s+grantRole', 'function\s+revokeRole', 'function\s+renounceRole'
)
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/utils/Pausable.sol' @('function\s+_pause', 'function\s+_unpause')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/utils/ReentrancyGuard.sol' @('modifier\s+nonReentrant')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/token/ERC20/ERC20.sol' @('function\s+transfer\(', 'function\s+approve\(', 'function\s+transferFrom\(')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/token/ERC20/extensions/ERC20Permit.sol' @('function\s+permit\(')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/token/ERC721/ERC721.sol' @('function\s+transferFrom\(', 'function\s+safeTransferFrom\(', 'function\s+_burn\(', 'function\s+_update\(')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/token/ERC20/utils/SafeERC20.sol' @('function\s+safeTransfer\(', 'function\s+safeTransferFrom\(', 'function\s+forceApprove\(')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/proxy/Clones.sol' @('function\s+cloneDeterministic\(')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol' @('function\s+isValidSignatureNow\(', 'function\s+isValidERC1271SignatureNow\(')
Assert-SourceSymbols 'lib/openzeppelin-contracts/contracts/utils/math/Math.sol' @('function\s+mulDiv\(')
Assert-SourceSymbols 'src/settlement/SettlementFeePolicy.sol' @('SIN_TOTAL_FEE_BPS\s*=\s*150', 'STABLECOIN_TOTAL_FEE_BPS\s*=\s*250')
Assert-SourceSymbols 'src/settlement/SettlementEngine.sol' @('fee\.totalFeeBps\s*==\s*150', 'fee\.totalFeeBps\s*==\s*250')
Assert-SourceSymbols 'src/receipt/ATPReceipt.sol' @('function\s+_update\(', 'Soulbound\(')

$checksumRows = @(Get-Content -LiteralPath $checksumsPath | Where-Object { $_.Trim() })
if ($checksumRows.Count -ne 3) { Add-Error 'audit checksum sidecar must bind exactly three artifacts' }
foreach ($line in $checksumRows) {
    if ($line -notmatch '^(?<hash>[0-9a-f]{64})  (?<name>[^\\/]+)$') {
        Add-Error "malformed audit checksum line: $line"
        continue
    }
    $path = Join-Path $auditDir $Matches['name']
    if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Sha $path) -cne $Matches['hash']) {
        Add-Error "audit artifact checksum mismatch: $($Matches['name'])"
    }
}

$report = Get-Content -Raw -LiteralPath $reportPath
foreach ($needle in @(
        'Verdict: PASS', 'claims changed: 53', 'path additions: 203', 'path removals: 1',
        'critical claims reviewed: 19', 'critical addition references reviewed: 147',
        'inherited additions reviewed: 46', 'catalog pairs: 201 -> 403',
        'CAEM-C4: ABSTRACT context only; full claim OPEN',
        'CAEM-L1: ABSTRACT context only; full claim OPEN',
        'All 83 full claims remain OPEN'
    )) {
    if ($report.IndexOf($needle, [System.StringComparison]::Ordinal) -lt 0) { Add-Error "report control phrase missing: $needle" }
}

if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output 'SEMANTIC_FOOTPRINT_REPAIR_V1_INDEPENDENT_AUDIT_OK verdict=PASS claims=83 changed=53 additions=203 removals=1 first_party=146 inherited=46 abstract_context=11 critical_claims=19 critical_refs=147 pairs=201->403 formulas=UNCHANGED assumptions=UNCHANGED statuses=OPEN c4=ABSTRACT_ONLY l1=ABSTRACT_ONLY'
