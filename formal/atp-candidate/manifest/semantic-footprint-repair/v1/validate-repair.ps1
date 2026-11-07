[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$versionDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repairDir = Split-Path -Parent $versionDir
$manifestDir = Split-Path -Parent $repairDir
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $manifestDir '..\..\..')).Path
$baselineReviewDir = Join-Path $manifestDir 'semantic-footprint-review'
$baselineReviewPath = Join-Path $baselineReviewDir 'semantic-footprint-review.json'
$baselineValidator = Join-Path $baselineReviewDir 'validate-semantic-footprint-review.ps1'
$catalogPath = Join-Path $manifestDir 'property-catalog.yaml'
$assumptionsPath = Join-Path $manifestDir 'assumptions.yaml'
$sourceMapPath = Join-Path $manifestDir 'source-map.csv'
$sourceManifestPath = Join-Path $manifestDir 'candidate-source-manifest.sha256'
$sourceManifestVerifier = Join-Path (Split-Path -Parent $manifestDir) 'toolchain\generate-source-manifest.ps1'
$proposalPath = Join-Path $versionDir 'repair-proposal.json'
$patchPlanPath = Join-Path $versionDir 'catalog-footprint-patch-plan.json'
$previewPath = Join-Path $versionDir 'property-catalog.repaired.preview.yaml'
$worklistPath = Join-Path $versionDir 'source-map-repair-worklist.csv'
$artifactChecksumsPath = Join-Path $versionDir 'repair-artifacts.sha256'

$errors = [System.Collections.Generic.List[string]]::new()
function Add-ValidationError([string]$Message) { $script:errors.Add($Message) }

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

function Get-StringArray([object]$Value, [string]$Field, [string]$Id) {
    if ($null -eq $Value) {
        Add-ValidationError "$Id has null $Field"
        return @()
    }
    $result = @($Value)
    foreach ($item in $result) {
        if ($item -isnot [string] -or [string]::IsNullOrWhiteSpace([string]$item)) {
            Add-ValidationError "$Id has empty or non-string item in $Field"
        }
    }
    return @($result | ForEach-Object { [string]$_ })
}

function Assert-NoDuplicates([string[]]$Values, [string]$Field, [string]$Id) {
    foreach ($duplicate in @($Values | Group-Object -CaseSensitive | Where-Object Count -gt 1)) {
        Add-ValidationError "$Id has duplicate $Field item: $($duplicate.Name)"
    }
}

function Assert-ExactArray([string[]]$Actual, [string[]]$Expected, [string]$Field, [string]$Id) {
    if (($Actual -join "`n") -cne ($Expected -join "`n")) {
        Add-ValidationError (
            "$Id $Field mismatch; actual=[$($Actual -join ', ')] expected=[$($Expected -join ', ')]"
        )
    }
}

function Assert-ExactFields([object]$Object, [string[]]$Expected, [string]$Id) {
    $actual = @($Object.PSObject.Properties.Name)
    Assert-ExactArray $actual $Expected 'fields' $Id
}

function Assert-RepositoryFile([string]$RelativePath, [string]$Id) {
    if (
        [string]::IsNullOrWhiteSpace($RelativePath) -or $RelativePath.Contains('\') -or
        $RelativePath -notmatch '^(?:src|script|lib)/[A-Za-z0-9_./-]+$' -or
        $RelativePath -match '(?:^|/)\.\.(?:/|$)'
    ) {
        Add-ValidationError "$Id has unsafe production path: $RelativePath"
        return
    }
    $candidate = Join-Path $repoRoot ($RelativePath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        Add-ValidationError "$Id path does not exist: $RelativePath"
        return
    }
    $resolved = (Resolve-Path -LiteralPath $candidate).Path
    $rootPrefix = $repoRoot.TrimEnd('\') + '\'
    if (-not $resolved.StartsWith($rootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        Add-ValidationError "$Id path escapes repository root: $RelativePath"
    }
}

function Expected-AdditionClassification([string]$PropertyId, [string]$Path) {
    if ($PropertyId -in @('CAEM-C4', 'CAEM-L1')) { return 'ABSTRACT_CONTEXT' }
    if ($Path.StartsWith('lib/', [System.StringComparison]::Ordinal)) {
        return 'CONCRETE_INHERITED_LIBRARY'
    }
    return 'CONCRETE_FIRST_PARTY'
}

function Expected-AdditionBasis([string]$Classification) {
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
        default { return '' }
    }
}

$requiredFiles = @(
    $baselineReviewPath, $baselineValidator, $catalogPath, $assumptionsPath, $sourceMapPath,
    $sourceManifestPath, $sourceManifestVerifier, $proposalPath, $patchPlanPath, $previewPath,
    $worklistPath, $artifactChecksumsPath
)
foreach ($path in $requiredFiles) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        Add-ValidationError "required file is missing: $path"
    }
}
if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

try { & $baselineValidator | Out-Null } catch {
    Add-ValidationError "baseline semantic review validator failed: $($_.Exception.Message)"
}
try { & $sourceManifestVerifier -Verify | Out-Null } catch {
    Add-ValidationError "candidate source manifest verifier failed: $($_.Exception.Message)"
}

$baselineReviewHash = Get-FileSha256 $baselineReviewPath
$catalogHash = Get-FileSha256 $catalogPath
$assumptionHash = Get-FileSha256 $assumptionsPath
$sourceMapHash = Get-FileSha256 $sourceMapPath
$sourceManifestHash = Get-FileSha256 $sourceManifestPath
$previewHash = Get-FileSha256 $previewPath

$expectedFrozenHashes = [ordered]@{
    baseline_review_sha256 = 'ece57f62381add430ed65c23bb1440917c15c0dc0fd6182423ea3bf523491d3d'
    baseline_catalog_sha256 = 'ddaff35acd0ca09b98ce0fec303ac791018b4f687e1db8282a2745cf0dc3e197'
    baseline_assumption_ledger_sha256 = '2c67ce243438424d5c96050823dd5657c9a541876d29f794103891532f60cd15'
    baseline_source_map_sha256 = '8589a2d56857ef02cf1cc1d1399eaf32d87947d7695dfec31e495497a20fdf00'
    baseline_candidate_source_manifest_sha256 = 'ae1ef27932bb3250e48792e4d766874de60d9027b68aabe1ef0b2c610e580329'
}
$actualFrozenHashes = [ordered]@{
    baseline_review_sha256 = $baselineReviewHash
    baseline_catalog_sha256 = $catalogHash
    baseline_assumption_ledger_sha256 = $assumptionHash
    baseline_source_map_sha256 = $sourceMapHash
    baseline_candidate_source_manifest_sha256 = $sourceManifestHash
}
foreach ($field in $expectedFrozenHashes.Keys) {
    if ($actualFrozenHashes[$field] -cne $expectedFrozenHashes[$field]) {
        Add-ValidationError "$field baseline drifted; proposal v1 must not be replayed"
    }
}

$baseline = Get-Content -Raw -LiteralPath $baselineReviewPath | ConvertFrom-Json
$catalogText = Get-Content -Raw -LiteralPath $catalogPath
$catalogMatches = @([regex]::Matches(
        $catalogText,
        '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
    ))
$catalogIds = @($catalogMatches | ForEach-Object { $_.Groups['id'].Value })
$catalogRows = @{}
$catalogFootprints = @{}
$catalogDependencies = @{}
$catalogStatuses = @{}
foreach ($match in $catalogMatches) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    $footprintMatch = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    $dependencyMatch = [regex]::Match($body, 'assumptions: \[(?<values>[^\]]*)\]')
    $statusMatch = [regex]::Match($body, 'status: (?<value>[A-Z_]+)\s*$')
    if (-not $footprintMatch.Success -or -not $dependencyMatch.Success -or -not $statusMatch.Success) {
        Add-ValidationError "cannot parse catalog row: $id"
        continue
    }
    $catalogRows[$id] = $match.Value
    $catalogFootprints[$id] = @(($footprintMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $catalogDependencies[$id] = @(($dependencyMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $catalogStatuses[$id] = $statusMatch.Groups['value'].Value
}
if ($catalogIds.Count -ne 83 -or @($catalogIds | Sort-Object -Unique).Count -ne 83) {
    Add-ValidationError 'current baseline catalog must retain exactly 83 unique rows'
}
foreach ($id in $catalogIds) {
    if ($catalogStatuses[$id] -cne 'OPEN') { Add-ValidationError "$id catalog gate is not OPEN" }
}

$sourceMap = @(Import-Csv -LiteralPath $sourceMapPath)
$sourceMapPairs = @($sourceMap | ForEach-Object { "$($_.property_id)|$($_.source_path)" })
if ($sourceMap.Count -ne 201 -or @($sourceMapPairs | Sort-Object -Unique).Count -ne 201) {
    Add-ValidationError 'shared source-map must remain the untouched 201-pair baseline'
}
foreach ($row in $sourceMap) {
    if ($row.status -cne 'OPEN') {
        Add-ValidationError "shared source-map gate is not OPEN: $($row.property_id)|$($row.source_path)"
    }
}

try { $proposal = Get-Content -Raw -LiteralPath $proposalPath | ConvertFrom-Json } catch {
    Add-ValidationError "repair proposal JSON parse failed: $($_.Exception.Message)"
    $proposal = $null
}
try { $patchPlan = Get-Content -Raw -LiteralPath $patchPlanPath | ConvertFrom-Json } catch {
    Add-ValidationError "patch plan JSON parse failed: $($_.Exception.Message)"
    $patchPlan = $null
}
if ($null -eq $proposal -or $null -eq $patchPlan) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

$proposalTopFields = @(
    'schema', 'version', 'scope', 'target_path', 'baseline_review_path',
    'baseline_review_sha256', 'baseline_catalog_sha256',
    'baseline_assumption_ledger_sha256', 'baseline_source_map_sha256',
    'baseline_candidate_source_manifest_sha256', 'expected_repaired_catalog_sha256',
    'claim_count', 'changed_claim_count', 'current_catalog_pair_count', 'addition_count',
    'removal_count', 'addition_class_counts', 'expected_repaired_pair_count',
    'all_full_claims_status', 'independent_review_status', 'claims'
)
Assert-ExactFields $proposal $proposalTopFields 'proposal'
if ($proposal.schema -cne 'atp-caem-semantic-footprint-repair-proposal-v1' -or
    $proposal.version -cne 'v1') {
    Add-ValidationError 'proposal schema/version mismatch'
}
if ($proposal.scope -cne 'Proposed catalog source_footprint repair only; no shared catalog or source-map mutation; no claim promotion') {
    Add-ValidationError 'proposal scope disclaimer changed'
}
if ($proposal.target_path -cne 'formal/atp-candidate/manifest/property-catalog.yaml' -or
    $proposal.baseline_review_path -cne 'formal/atp-candidate/manifest/semantic-footprint-review/semantic-footprint-review.json') {
    Add-ValidationError 'proposal target or baseline review path changed'
}
foreach ($field in $actualFrozenHashes.Keys) {
    if ([string]$proposal.$field -cne $actualFrozenHashes[$field]) {
        Add-ValidationError "proposal $field does not bind the frozen baseline"
    }
}
if ([string]$proposal.expected_repaired_catalog_sha256 -cne $previewHash) {
    Add-ValidationError 'proposal expected repaired catalog hash differs from preview'
}
if (
    [int]$proposal.claim_count -ne 83 -or [int]$proposal.changed_claim_count -ne 53 -or
    [int]$proposal.current_catalog_pair_count -ne 201 -or [int]$proposal.addition_count -ne 203 -or
    [int]$proposal.removal_count -ne 1 -or [int]$proposal.expected_repaired_pair_count -ne 403
) {
    Add-ValidationError 'proposal frozen claim/operation/pair counts changed'
}
Assert-ExactFields $proposal.addition_class_counts @(
    'CONCRETE_FIRST_PARTY', 'CONCRETE_INHERITED_LIBRARY', 'ABSTRACT_CONTEXT'
) 'proposal addition_class_counts'
if (
    [int]$proposal.addition_class_counts.CONCRETE_FIRST_PARTY -ne 146 -or
    [int]$proposal.addition_class_counts.CONCRETE_INHERITED_LIBRARY -ne 46 -or
    [int]$proposal.addition_class_counts.ABSTRACT_CONTEXT -ne 11
) {
    Add-ValidationError 'proposal addition classification counts changed'
}
if ($proposal.all_full_claims_status -cne 'OPEN' -or
    $proposal.independent_review_status -cne 'OPEN') {
    Add-ValidationError 'proposal full-claim and independent-review gates must remain OPEN'
}

$claimFields = @(
    'property_id', 'assumption_dependencies', 'baseline_adequacy_status',
    'current_declared_paths', 'additions', 'removals', 'proposed_source_footprint',
    'expected_pair_delta', 'repair_disposition', 'anchor_families_to_map',
    'full_claim_status', 'reviewer_status'
)
$additionFields = @('path', 'classification', 'basis')
$removalFields = @('path', 'classification', 'basis')
$proposalClaims = @($proposal.claims)
$proposalIds = @($proposalClaims | ForEach-Object { [string]$_.property_id })
$baselineClaims = @($baseline.claims)
$baselineIds = @($baselineClaims | ForEach-Object { [string]$_.property_id })
if ($proposalClaims.Count -ne 83 -or @($proposalIds | Sort-Object -Unique).Count -ne 83) {
    Add-ValidationError 'proposal must contain exactly 83 unique claim rows'
}
Assert-ExactArray $proposalIds $catalogIds 'catalog order and IDs' 'proposal'
Assert-ExactArray $proposalIds $baselineIds 'baseline review order and IDs' 'proposal'

$expectedWorklist = [System.Collections.Generic.List[object]]::new()
$expectedChangedIds = [System.Collections.Generic.List[string]]::new()
$expectedProposalPairs = [System.Collections.Generic.List[string]]::new()
$sequence = 0
$observedClassCounts = @{ CONCRETE_FIRST_PARTY = 0; CONCRETE_INHERITED_LIBRARY = 0; ABSTRACT_CONTEXT = 0 }
$observedAdditions = 0
$observedRemovals = 0

foreach ($claim in $proposalClaims) {
    $id = [string]$claim.property_id
    Assert-ExactFields $claim $claimFields $id
    $baselineClaim = @($baselineClaims | Where-Object property_id -ceq $id)
    if ($baselineClaim.Count -ne 1) {
        Add-ValidationError "$id baseline review row missing or duplicated"
        continue
    }
    $baselineClaim = $baselineClaim[0]
    $dependencies = @(Get-StringArray $claim.assumption_dependencies 'assumption_dependencies' $id)
    $current = @(Get-StringArray $claim.current_declared_paths 'current_declared_paths' $id)
    $proposedPaths = @(Get-StringArray $claim.proposed_source_footprint 'proposed_source_footprint' $id)
    $anchorFamilies = @(Get-StringArray $claim.anchor_families_to_map 'anchor_families_to_map' $id)
    foreach ($set in @(
        @{ value = $dependencies; name = 'assumption_dependencies' },
        @{ value = $current; name = 'current_declared_paths' },
        @{ value = $proposedPaths; name = 'proposed_source_footprint' },
        @{ value = $anchorFamilies; name = 'anchor_families_to_map' }
    )) { Assert-NoDuplicates $set.value $set.name $id }
    Assert-ExactArray $dependencies @($baselineClaim.assumption_dependencies) 'baseline dependencies' $id
    Assert-ExactArray $dependencies @($catalogDependencies[$id]) 'catalog dependencies' $id
    Assert-ExactArray $current @($baselineClaim.declared_paths) 'baseline declared paths' $id
    Assert-ExactArray $current @($catalogFootprints[$id]) 'catalog declared paths' $id
    Assert-ExactArray $proposedPaths @($baselineClaim.semantically_required_paths) 'reviewed required paths' $id
    Assert-ExactArray $anchorFamilies @($baselineClaim.missing_symbol_families) 'reviewed anchor families' $id
    if ([string]$claim.baseline_adequacy_status -cne [string]$baselineClaim.adequacy_status) {
        Add-ValidationError "$id baseline adequacy label changed"
    }
    foreach ($path in @($current + $proposedPaths | Sort-Object -Unique)) {
        Assert-RepositoryFile $path $id
    }
    foreach ($path in $proposedPaths) { $expectedProposalPairs.Add("$id|$path") }

    $expectedMissing = @($baselineClaim.missing_paths | ForEach-Object { [string]$_ })
    $expectedDeclaredOnly = @($baselineClaim.declared_but_not_required_paths |
        ForEach-Object { [string]$_ })
    $additionObjects = @($claim.additions)
    $removalObjects = @($claim.removals)
    $additionPaths = @($additionObjects | ForEach-Object { [string]$_.path })
    $removalPaths = @($removalObjects | ForEach-Object { [string]$_.path })
    Assert-NoDuplicates $additionPaths 'addition paths' $id
    Assert-NoDuplicates $removalPaths 'removal paths' $id
    Assert-ExactArray $additionPaths $expectedMissing 'baseline missing-path additions' $id
    Assert-ExactArray $removalPaths $expectedDeclaredOnly 'baseline declared-only removals' $id
    if ($additionObjects.Count -ne 0 -or $removalObjects.Count -ne 0) {
        $expectedChangedIds.Add($id)
    }

    foreach ($addition in $additionObjects) {
        Assert-ExactFields $addition $additionFields "$id addition"
        $path = [string]$addition.path
        $classification = Expected-AdditionClassification $id $path
        $basis = Expected-AdditionBasis $classification
        if ([string]$addition.classification -cne $classification -or
            [string]$addition.basis -cne $basis) {
            Add-ValidationError "$id addition classification/basis mismatch: $path"
        }
        $observedClassCounts[$classification] += 1
        $observedAdditions += 1
        $sequence += 1
        $anchorRequirement = if ($anchorFamilies.Count -eq 0) {
            'Add independently reviewed source symbols for the claim before shared source-map mutation.'
        } else { $anchorFamilies -join '; ' }
        $expectedWorklist.Add([pscustomobject][ordered]@{
            sequence = [string]$sequence
            property_id = $id
            operation = 'ADD'
            path = $path
            classification = $classification
            pair_delta = '1'
            anchor_requirement = $anchorRequirement
            full_claim_status = 'OPEN'
            reviewer_status = 'OPEN'
        })
    }
    foreach ($removal in $removalObjects) {
        Assert-ExactFields $removal $removalFields "$id removal"
        $path = [string]$removal.path
        if (
            $id -cne 'CAEM-PAY-07' -or $path -cne 'src/libraries/ATPConstants.sol' -or
            [string]$removal.classification -cne 'DECLARED_IRRELEVANT_REMOVAL' -or
            [string]$removal.basis -cne 'ATPConstants contains no fee-rate symbol; FeePolicy, Engine, Core, and ATPTypes are the reviewed semantic rate surface.'
        ) {
            Add-ValidationError "$id contains an unauthorized removal or removal classification: $path"
        }
        $observedRemovals += 1
        $sequence += 1
        $expectedWorklist.Add([pscustomobject][ordered]@{
            sequence = [string]$sequence
            property_id = $id
            operation = 'REMOVE'
            path = $path
            classification = 'DECLARED_IRRELEVANT_REMOVAL'
            pair_delta = '-1'
            anchor_requirement = 'Remove the existing catalog/source-map pair only after independent approval of the replacement fee-rate footprint.'
            full_claim_status = 'OPEN'
            reviewer_status = 'OPEN'
        })
    }

    $expectedDelta = $expectedMissing.Count - $expectedDeclaredOnly.Count
    if ([int]$claim.expected_pair_delta -ne $expectedDelta) {
        Add-ValidationError "$id expected_pair_delta mismatch"
    }
    $expectedDisposition = if ([string]$baselineClaim.adequacy_status -ceq 'ADEQUATE') {
        'UNCHANGED_ADEQUATE_CLAIM_OPEN'
    } elseif ([string]$baselineClaim.adequacy_status -ceq 'ABSTRACT_ONLY') {
        'ABSTRACT_CONTEXT_EXPANDED_ABSTRACT_PROOF_OPEN'
    } else { 'CONCRETE_FOOTPRINT_REPAIRED_CLAIM_OPEN' }
    if ([string]$claim.repair_disposition -cne $expectedDisposition) {
        Add-ValidationError "$id repair disposition mismatch"
    }
    if ($claim.full_claim_status -cne 'OPEN' -or $claim.reviewer_status -cne 'OPEN') {
        Add-ValidationError "$id claim/reviewer gates must remain OPEN"
    }
}

if ($observedAdditions -ne 203 -or $observedRemovals -ne 1 -or
    $expectedChangedIds.Count -ne 53) {
    Add-ValidationError 'derived repair operation counts differ from 203 additions, 1 removal, 53 claims'
}
if (
    $observedClassCounts.CONCRETE_FIRST_PARTY -ne 146 -or
    $observedClassCounts.CONCRETE_INHERITED_LIBRARY -ne 46 -or
    $observedClassCounts.ABSTRACT_CONTEXT -ne 11
) {
    Add-ValidationError 'derived addition classification counts changed'
}
if ($expectedProposalPairs.Count -ne 403 -or
    @($expectedProposalPairs | Sort-Object -Unique).Count -ne 403) {
    Add-ValidationError 'proposed claim/path set must contain exactly 403 unique pairs'
}
$abstractProposalIds = @($proposalClaims | Where-Object {
        $_.repair_disposition -ceq 'ABSTRACT_CONTEXT_EXPANDED_ABSTRACT_PROOF_OPEN'
    } | ForEach-Object property_id)
Assert-ExactArray $abstractProposalIds @('CAEM-C4', 'CAEM-L1') 'abstract repair claim set' 'proposal'

$worklist = @(Import-Csv -LiteralPath $worklistPath)
$worklistFields = @(
    'sequence', 'property_id', 'operation', 'path', 'classification', 'pair_delta',
    'anchor_requirement', 'full_claim_status', 'reviewer_status'
)
if ($worklist.Count -ne 204) { Add-ValidationError 'source-map repair worklist must contain 204 rows' }
if ($worklist.Count -ne 0) { Assert-ExactFields $worklist[0] $worklistFields 'worklist' }
if ((@($worklist) | ConvertTo-Json -Depth 5 -Compress) -cne
    (@($expectedWorklist) | ConvertTo-Json -Depth 5 -Compress)) {
    Add-ValidationError 'source-map repair worklist is stale or differs from the exact proposal operations'
}

$patchTopFields = @(
    'schema', 'version', 'target_path', 'precondition_target_sha256',
    'expected_postcondition_target_sha256', 'application_contract', 'operation_count',
    'addition_count', 'removal_count', 'baseline_pair_count',
    'expected_pair_count_after_catalog_and_anchor_repair', 'catalog_apply_status',
    'source_map_apply_status', 'all_full_claims_status', 'operations'
)
Assert-ExactFields $patchPlan $patchTopFields 'patch plan'
if ($patchPlan.schema -cne 'atp-caem-catalog-footprint-patch-plan-v1' -or
    $patchPlan.version -cne 'v1' -or
    $patchPlan.target_path -cne 'formal/atp-candidate/manifest/property-catalog.yaml') {
    Add-ValidationError 'patch plan schema/version/target mismatch'
}
if ($patchPlan.precondition_target_sha256 -cne $catalogHash -or
    $patchPlan.expected_postcondition_target_sha256 -cne $previewHash) {
    Add-ValidationError 'patch plan precondition or postcondition hash mismatch'
}
if ($patchPlan.application_contract -cne 'For each operation in catalog order, require one matching property row and baseline_row_sha256, replace old_fragment exactly once with new_fragment, preserve every other byte, then require the postcondition hash. Refuse on any drift.') {
    Add-ValidationError 'patch plan application contract changed'
}
if (
    [int]$patchPlan.operation_count -ne 53 -or [int]$patchPlan.addition_count -ne 203 -or
    [int]$patchPlan.removal_count -ne 1 -or [int]$patchPlan.baseline_pair_count -ne 201 -or
    [int]$patchPlan.expected_pair_count_after_catalog_and_anchor_repair -ne 403
) {
    Add-ValidationError 'patch plan frozen counts changed'
}
if (
    $patchPlan.catalog_apply_status -cne 'NOT_APPLIED_PENDING_INDEPENDENT_REVIEW' -or
    $patchPlan.source_map_apply_status -cne 'NOT_APPLIED_PENDING_203_ADDITION_ANCHORS_AND_1_REMOVAL' -or
    $patchPlan.all_full_claims_status -cne 'OPEN'
) {
    Add-ValidationError 'patch plan application/full-claim gates must remain pending and OPEN'
}

$patchOperationFields = @(
    'property_id', 'operation', 'expected_row_occurrences', 'baseline_row_sha256',
    'old_fragment', 'new_fragment', 'additions', 'removals', 'expected_pair_delta',
    'full_claim_status'
)
$patchOperations = @($patchPlan.operations)
$patchIds = @($patchOperations | ForEach-Object { [string]$_.property_id })
Assert-ExactArray $patchIds @($expectedChangedIds) 'changed claim order' 'patch plan'
if ($patchOperations.Count -ne 53 -or @($patchIds | Sort-Object -Unique).Count -ne 53) {
    Add-ValidationError 'patch plan must contain exactly 53 unique property operations'
}

$simulatedCatalog = $catalogText
foreach ($operation in $patchOperations) {
    $id = [string]$operation.property_id
    Assert-ExactFields $operation $patchOperationFields "$id patch operation"
    $proposalClaim = @($proposalClaims | Where-Object property_id -ceq $id)[0]
    $oldPaths = @($proposalClaim.current_declared_paths | ForEach-Object { [string]$_ })
    $newPaths = @($proposalClaim.proposed_source_footprint | ForEach-Object { [string]$_ })
    $expectedOldFragment = 'source_footprint: [' + ($oldPaths -join ', ') + ']'
    $expectedNewFragment = 'source_footprint: [' + ($newPaths -join ', ') + ']'
    if ($operation.operation -cne 'REPLACE_EXACT_SOURCE_FOOTPRINT_FRAGMENT' -or
        [int]$operation.expected_row_occurrences -ne 1 -or
        $operation.old_fragment -cne $expectedOldFragment -or
        $operation.new_fragment -cne $expectedNewFragment -or
        $operation.baseline_row_sha256 -cne (Get-TextSha256 $catalogRows[$id]) -or
        $operation.full_claim_status -cne 'OPEN') {
        Add-ValidationError "$id patch operation does not match the frozen catalog/proposal"
    }
    Assert-ExactArray @($operation.additions | ForEach-Object { [string]$_ }) @(
        $proposalClaim.additions | ForEach-Object { [string]$_.path }
    ) 'patch additions' $id
    Assert-ExactArray @($operation.removals | ForEach-Object { [string]$_ }) @(
        $proposalClaim.removals | ForEach-Object { [string]$_.path }
    ) 'patch removals' $id
    if ([int]$operation.expected_pair_delta -ne [int]$proposalClaim.expected_pair_delta) {
        Add-ValidationError "$id patch pair delta mismatch"
    }

    $rowPattern = '(?m)^\s*- \{id: ' + [regex]::Escape($id) + ',.*\}$'
    $rowMatches = @([regex]::Matches($simulatedCatalog, $rowPattern))
    if ($rowMatches.Count -ne 1) {
        Add-ValidationError "$id simulated target row occurrence count is $($rowMatches.Count)"
        continue
    }
    $currentRow = $rowMatches[0].Value
    if ((Get-TextSha256 $currentRow) -cne [string]$operation.baseline_row_sha256) {
        Add-ValidationError "$id simulated row hash failed before replacement"
        continue
    }
    if (([regex]::Matches($currentRow, [regex]::Escape([string]$operation.old_fragment))).Count -ne 1) {
        Add-ValidationError "$id old fragment is not unique in simulated row"
        continue
    }
    $newRow = $currentRow.Replace([string]$operation.old_fragment, [string]$operation.new_fragment)
    $simulatedCatalog = $simulatedCatalog.Substring(0, $rowMatches[0].Index) + $newRow +
        $simulatedCatalog.Substring($rowMatches[0].Index + $rowMatches[0].Length)
}

$previewText = Get-Content -Raw -LiteralPath $previewPath
if ($simulatedCatalog -cne $previewText) {
    Add-ValidationError 'preview catalog is not the byte-exact result of the deterministic patch plan'
}
if ((Get-TextSha256 $simulatedCatalog) -cne $previewHash) {
    Add-ValidationError 'in-memory patch simulation hash differs from preview file hash'
}

$previewMatches = @([regex]::Matches(
        $previewText,
        '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
    ))
if ($previewMatches.Count -ne 83) { Add-ValidationError 'preview catalog must contain 83 rows' }
foreach ($match in $previewMatches) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    $footprintMatch = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    $dependencyMatch = [regex]::Match($body, 'assumptions: \[(?<values>[^\]]*)\]')
    $statusMatch = [regex]::Match($body, 'status: (?<value>[A-Z_]+)\s*$')
    if (-not $footprintMatch.Success -or -not $dependencyMatch.Success -or -not $statusMatch.Success) {
        Add-ValidationError "cannot parse preview row: $id"
        continue
    }
    $previewPaths = @(($footprintMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $previewDependencies = @(($dependencyMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
    $proposalClaim = @($proposalClaims | Where-Object property_id -ceq $id)
    if ($proposalClaim.Count -ne 1) {
        Add-ValidationError "$id preview has no unique proposal row"
        continue
    }
    Assert-ExactArray $previewPaths @($proposalClaim[0].proposed_source_footprint) 'preview footprint' $id
    Assert-ExactArray $previewDependencies @($proposalClaim[0].assumption_dependencies) 'preview dependencies' $id
    if ($statusMatch.Groups['value'].Value -cne 'OPEN') {
        Add-ValidationError "$id preview full claim must remain OPEN"
    }
}

$expectedChecksumLines = foreach ($path in @($patchPlanPath, $previewPath, $proposalPath, $worklistPath) |
    Sort-Object) {
    "$(Get-FileSha256 $path)  $([System.IO.Path]::GetFileName($path))"
}
$recordedChecksumLines = @(Get-Content -LiteralPath $artifactChecksumsPath)
Assert-ExactArray $recordedChecksumLines @($expectedChecksumLines) 'artifact checksums' 'repair v1'

if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output (
    'SEMANTIC_FOOTPRINT_REPAIR_V1_OK claims=83 changed=53 additions=203 ' +
    'concrete_first_party=146 concrete_inherited=46 abstract_context=11 removals=1 ' +
    'pairs=201->403 shared_mutation=NONE catalog_apply=PENDING source_map_apply=PENDING ' +
    'full_claims=OPEN independent_review=OPEN'
)
