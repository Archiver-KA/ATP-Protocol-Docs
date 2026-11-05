[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$versionDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repairDir = Split-Path -Parent $versionDir
$manifestDir = Split-Path -Parent $repairDir
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $manifestDir '..\..\..')).Path
$baselineReviewPath = Join-Path $manifestDir 'semantic-footprint-review\semantic-footprint-review.json'
$catalogPath = Join-Path $manifestDir 'property-catalog.yaml'
$assumptionsPath = Join-Path $manifestDir 'assumptions.yaml'
$sourceMapPath = Join-Path $manifestDir 'source-map.csv'
$sourceManifestPath = Join-Path $manifestDir 'candidate-source-manifest.sha256'

$proposalPath = Join-Path $versionDir 'repair-proposal.json'
$patchPlanPath = Join-Path $versionDir 'catalog-footprint-patch-plan.json'
$previewPath = Join-Path $versionDir 'property-catalog.repaired.preview.yaml'
$worklistPath = Join-Path $versionDir 'source-map-repair-worklist.csv'
$artifactChecksumsPath = Join-Path $versionDir 'repair-artifacts.sha256'

function Get-FileSha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

function Get-TextSha256([string]$Text) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        return ([System.BitConverter]::ToString(
                $sha.ComputeHash([System.Text.UTF8Encoding]::new($false).GetBytes($Text))
            ) -replace '-', '').ToLowerInvariant()
    } finally {
        $sha.Dispose()
    }
}

function Write-Utf8NoBom([string]$Path, [string]$Text) {
    [System.IO.File]::WriteAllText($Path, $Text, [System.Text.UTF8Encoding]::new($false))
}

function Classify-Addition([string]$PropertyId, [string]$Path) {
    if ($PropertyId -in @('CAEM-C4', 'CAEM-L1')) { return 'ABSTRACT_CONTEXT' }
    if ($Path.StartsWith('lib/', [System.StringComparison]::Ordinal)) {
        return 'CONCRETE_INHERITED_LIBRARY'
    }
    return 'CONCRETE_FIRST_PARTY'
}

function Addition-Basis([string]$Classification) {
    switch ($Classification) {
        'ABSTRACT_CONTEXT' {
            return 'Expands the concrete source context for an ABSTRACT_ONLY claim; it cannot discharge the remaining theorem, fairness, knowledge, environment, or refinement obligations.'
        }
        'CONCRETE_INHERITED_LIBRARY' {
            return 'Inherited library code contains concrete behavior named by the claim and must be anchored with the first-party caller.'
        }
        'CONCRETE_FIRST_PARTY' {
            return 'First-party implementation code was identified as semantically required by the frozen 83-claim baseline review.'
        }
        default { throw "unsupported classification: $Classification" }
    }
}

$baselineReviewHash = Get-FileSha256 $baselineReviewPath
$catalogHash = Get-FileSha256 $catalogPath
$assumptionHash = Get-FileSha256 $assumptionsPath
$sourceMapHash = Get-FileSha256 $sourceMapPath
$sourceManifestHash = Get-FileSha256 $sourceManifestPath

$baseline = Get-Content -Raw -LiteralPath $baselineReviewPath | ConvertFrom-Json
if ($baseline.schema -cne 'atp-caem-semantic-footprint-review-v1') {
    throw "unsupported baseline review schema: $($baseline.schema)"
}
if ([int]$baseline.claim_count -ne 83 -or $baseline.all_full_claims_status -cne 'OPEN') {
    throw 'baseline review must contain 83 claims with every full claim OPEN'
}

$catalogText = Get-Content -Raw -LiteralPath $catalogPath
$catalogMatches = @([regex]::Matches(
        $catalogText,
        '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
    ))
if ($catalogMatches.Count -ne 83) { throw "expected 83 catalog rows, found $($catalogMatches.Count)" }
$catalogIds = @($catalogMatches | ForEach-Object { $_.Groups['id'].Value })
$baselineClaims = @($baseline.claims)
$baselineIds = @($baselineClaims | ForEach-Object property_id)
if (($catalogIds -join "`n") -cne ($baselineIds -join "`n")) {
    throw 'baseline review IDs/order differ from current catalog'
}

$previewText = $catalogText
$proposalClaims = [System.Collections.Generic.List[object]]::new()
$patchOperations = [System.Collections.Generic.List[object]]::new()
$worklistRows = [System.Collections.Generic.List[object]]::new()
$sequence = 0
$additionCounts = [ordered]@{
    CONCRETE_FIRST_PARTY = 0
    CONCRETE_INHERITED_LIBRARY = 0
    ABSTRACT_CONTEXT = 0
}
$removalCount = 0

foreach ($claim in $baselineClaims) {
    $id = [string]$claim.property_id
    $declared = @($claim.declared_paths | ForEach-Object { [string]$_ })
    $proposed = @($claim.semantically_required_paths | ForEach-Object { [string]$_ })
    $missing = @($claim.missing_paths | ForEach-Object { [string]$_ })
    $declaredOnly = @($claim.declared_but_not_required_paths | ForEach-Object { [string]$_ })
    $anchorFamilies = @($claim.missing_symbol_families | ForEach-Object { [string]$_ })

    $additions = [System.Collections.Generic.List[object]]::new()
    foreach ($path in $missing) {
        $classification = Classify-Addition $id $path
        $additionCounts[$classification] += 1
        $basis = Addition-Basis $classification
        $additions.Add([pscustomobject][ordered]@{
            path = $path
            classification = $classification
            basis = $basis
        })
        $sequence += 1
        $anchorRequirement = if ($anchorFamilies.Count -eq 0) {
            'Add independently reviewed source symbols for the claim before shared source-map mutation.'
        } else {
            ($anchorFamilies -join '; ')
        }
        $worklistRows.Add([pscustomobject][ordered]@{
            sequence = $sequence
            property_id = $id
            operation = 'ADD'
            path = $path
            classification = $classification
            pair_delta = 1
            anchor_requirement = $anchorRequirement
            full_claim_status = 'OPEN'
            reviewer_status = 'OPEN'
        })
    }

    $removals = [System.Collections.Generic.List[object]]::new()
    foreach ($path in $declaredOnly) {
        if ($id -cne 'CAEM-PAY-07' -or $path -cne 'src/libraries/ATPConstants.sol') {
            throw "unexpected removal outside the reviewed PAY-07 mismatch: $id|$path"
        }
        $removalCount += 1
        $removals.Add([pscustomobject][ordered]@{
            path = $path
            classification = 'DECLARED_IRRELEVANT_REMOVAL'
            basis = 'ATPConstants contains no fee-rate symbol; FeePolicy, Engine, Core, and ATPTypes are the reviewed semantic rate surface.'
        })
        $sequence += 1
        $worklistRows.Add([pscustomobject][ordered]@{
            sequence = $sequence
            property_id = $id
            operation = 'REMOVE'
            path = $path
            classification = 'DECLARED_IRRELEVANT_REMOVAL'
            pair_delta = -1
            anchor_requirement = 'Remove the existing catalog/source-map pair only after independent approval of the replacement fee-rate footprint.'
            full_claim_status = 'OPEN'
            reviewer_status = 'OPEN'
        })
    }

    $disposition = if ([string]$claim.adequacy_status -ceq 'ADEQUATE') {
        'UNCHANGED_ADEQUATE_CLAIM_OPEN'
    } elseif ([string]$claim.adequacy_status -ceq 'ABSTRACT_ONLY') {
        'ABSTRACT_CONTEXT_EXPANDED_ABSTRACT_PROOF_OPEN'
    } else {
        'CONCRETE_FOOTPRINT_REPAIRED_CLAIM_OPEN'
    }

    $proposalClaims.Add([pscustomobject][ordered]@{
        property_id = $id
        assumption_dependencies = @($claim.assumption_dependencies)
        baseline_adequacy_status = [string]$claim.adequacy_status
        current_declared_paths = $declared
        additions = @($additions)
        removals = @($removals)
        proposed_source_footprint = $proposed
        expected_pair_delta = $missing.Count - $declaredOnly.Count
        repair_disposition = $disposition
        anchor_families_to_map = $anchorFamilies
        full_claim_status = 'OPEN'
        reviewer_status = 'OPEN'
    })

    if ($missing.Count -ne 0 -or $declaredOnly.Count -ne 0) {
        $rowPattern = '(?m)^\s*- \{id: ' + [regex]::Escape($id) + ',.*\}$'
        $rowMatches = @([regex]::Matches($previewText, $rowPattern))
        if ($rowMatches.Count -ne 1) { throw "$id must have exactly one catalog row" }
        $oldRow = $rowMatches[0].Value
        $oldFragment = 'source_footprint: [' + ($declared -join ', ') + ']'
        $newFragment = 'source_footprint: [' + ($proposed -join ', ') + ']'
        $fragmentCount = ([regex]::Matches($oldRow, [regex]::Escape($oldFragment))).Count
        if ($fragmentCount -ne 1) { throw "$id old footprint fragment is not unique in its row" }
        $newRow = $oldRow.Replace($oldFragment, $newFragment)
        $previewText = $previewText.Substring(0, $rowMatches[0].Index) + $newRow +
            $previewText.Substring($rowMatches[0].Index + $rowMatches[0].Length)

        $patchOperations.Add([pscustomobject][ordered]@{
            property_id = $id
            operation = 'REPLACE_EXACT_SOURCE_FOOTPRINT_FRAGMENT'
            expected_row_occurrences = 1
            baseline_row_sha256 = Get-TextSha256 $oldRow
            old_fragment = $oldFragment
            new_fragment = $newFragment
            additions = @($missing)
            removals = @($declaredOnly)
            expected_pair_delta = $missing.Count - $declaredOnly.Count
            full_claim_status = 'OPEN'
        })
    }
}

Write-Utf8NoBom $previewPath $previewText
$previewHash = Get-FileSha256 $previewPath
$currentPairCount = @(Import-Csv -LiteralPath $sourceMapPath).Count
$proposedPairCount = @($proposalClaims | ForEach-Object {
        @($_.proposed_source_footprint)
    }).Count
$additionCount = $additionCounts.CONCRETE_FIRST_PARTY +
    $additionCounts.CONCRETE_INHERITED_LIBRARY + $additionCounts.ABSTRACT_CONTEXT
$changedClaimCount = @($proposalClaims | Where-Object {
        @($_.additions).Count -ne 0 -or @($_.removals).Count -ne 0
    }).Count

$proposal = [pscustomobject][ordered]@{
    schema = 'atp-caem-semantic-footprint-repair-proposal-v1'
    version = 'v1'
    scope = 'Proposed catalog source_footprint repair only; no shared catalog or source-map mutation; no claim promotion'
    target_path = 'formal/atp-candidate/manifest/property-catalog.yaml'
    baseline_review_path = 'formal/atp-candidate/manifest/semantic-footprint-review/semantic-footprint-review.json'
    baseline_review_sha256 = $baselineReviewHash
    baseline_catalog_sha256 = $catalogHash
    baseline_assumption_ledger_sha256 = $assumptionHash
    baseline_source_map_sha256 = $sourceMapHash
    baseline_candidate_source_manifest_sha256 = $sourceManifestHash
    expected_repaired_catalog_sha256 = $previewHash
    claim_count = 83
    changed_claim_count = $changedClaimCount
    current_catalog_pair_count = $currentPairCount
    addition_count = $additionCount
    removal_count = $removalCount
    addition_class_counts = $additionCounts
    expected_repaired_pair_count = $proposedPairCount
    all_full_claims_status = 'OPEN'
    independent_review_status = 'OPEN'
    claims = @($proposalClaims)
}
Write-Utf8NoBom $proposalPath (($proposal | ConvertTo-Json -Depth 14) + "`n")

$patchPlan = [pscustomobject][ordered]@{
    schema = 'atp-caem-catalog-footprint-patch-plan-v1'
    version = 'v1'
    target_path = 'formal/atp-candidate/manifest/property-catalog.yaml'
    precondition_target_sha256 = $catalogHash
    expected_postcondition_target_sha256 = $previewHash
    application_contract = 'For each operation in catalog order, require one matching property row and baseline_row_sha256, replace old_fragment exactly once with new_fragment, preserve every other byte, then require the postcondition hash. Refuse on any drift.'
    operation_count = $patchOperations.Count
    addition_count = $additionCount
    removal_count = $removalCount
    baseline_pair_count = $currentPairCount
    expected_pair_count_after_catalog_and_anchor_repair = $proposedPairCount
    catalog_apply_status = 'NOT_APPLIED_PENDING_INDEPENDENT_REVIEW'
    source_map_apply_status = 'NOT_APPLIED_PENDING_203_ADDITION_ANCHORS_AND_1_REMOVAL'
    all_full_claims_status = 'OPEN'
    operations = @($patchOperations)
}
Write-Utf8NoBom $patchPlanPath (($patchPlan | ConvertTo-Json -Depth 12) + "`n")

$csv = @($worklistRows) | ConvertTo-Csv -NoTypeInformation
Write-Utf8NoBom $worklistPath (($csv -join "`n") + "`n")

$checksumLines = foreach ($path in @($patchPlanPath, $previewPath, $proposalPath, $worklistPath) |
    Sort-Object) {
    "$(Get-FileSha256 $path)  $([System.IO.Path]::GetFileName($path))"
}
Write-Utf8NoBom $artifactChecksumsPath (($checksumLines -join "`n") + "`n")

Write-Output (
    "REPAIR_ARTIFACTS_WRITTEN claims=83 changed=$changedClaimCount additions=$additionCount " +
    "concrete_first_party=$($additionCounts.CONCRETE_FIRST_PARTY) " +
    "concrete_inherited=$($additionCounts.CONCRETE_INHERITED_LIBRARY) " +
    "abstract_context=$($additionCounts.ABSTRACT_CONTEXT) removals=$removalCount " +
    "pairs=$currentPairCount->$proposedPairCount shared_mutation=NONE full_claims=OPEN"
)
