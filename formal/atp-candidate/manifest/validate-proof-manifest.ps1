[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$manifestDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (Resolve-Path (Join-Path $manifestDir '..\..\..')).Path
$manifestPath = Join-Path $manifestDir 'proof-manifest.yaml'
$raw = Get-Content -Raw -LiteralPath $manifestPath
$errors = [System.Collections.Generic.List[string]]::new()
$checked = [System.Collections.Generic.List[string]]::new()

function Get-Section([string]$Name, [string]$NextPattern = '^[A-Za-z_][A-Za-z0-9_]*:') {
    $pattern = "(?ms)^$([regex]::Escape($Name)):\s*(?<body>.*?)(?=$NextPattern|\z)"
    $matches = [regex]::Matches($raw, $pattern)
    if ($matches.Count -ne 1) {
        $errors.Add("section $Name count was $($matches.Count), expected 1")
        return ''
    }
    return $matches[0].Groups['body'].Value
}

function Get-Field([string]$Body, [string]$Key, [bool]$Required = $true) {
    $pattern = "(?m)^\s*$([regex]::Escape($Key)):\s*(?<value>\S+)\s*$"
    $matches = [regex]::Matches($Body, $pattern)
    if ($matches.Count -eq 0 -and !$Required) { return $null }
    if ($matches.Count -ne 1) {
        $errors.Add("field $Key count was $($matches.Count), expected 1")
        return $null
    }
    return $matches[0].Groups['value'].Value
}

function Test-ArtifactHash([string]$Label, [string]$RelativePath, [string]$ExpectedHash) {
    if (!$RelativePath -or !$ExpectedHash) { return }
    if ($ExpectedHash -notmatch '^[0-9a-f]{64}$') {
        $errors.Add("$Label has malformed SHA-256 $ExpectedHash")
        return
    }
    $absolutePath = Join-Path $repoRoot ($RelativePath -replace '/', '\')
    if (!(Test-Path -LiteralPath $absolutePath -PathType Leaf)) {
        $errors.Add("$Label artifact missing: $RelativePath")
        return
    }
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $absolutePath).Hash.ToLowerInvariant()
    if ($actual -ne $ExpectedHash) {
        $errors.Add("$Label hash mismatch: expected $ExpectedHash actual $actual")
        return
    }
    $checked.Add($Label)
}

function Test-OptionalArtifactPair(
    [string]$Body,
    [string]$PathField,
    [string]$HashField,
    [string]$Label
) {
    $path = Get-Field $Body $PathField $false
    $hash = Get-Field $Body $HashField $false
    if (($null -eq $path) -xor ($null -eq $hash)) {
        $errors.Add("$Label has an incomplete $PathField/$HashField binding")
    } elseif ($null -ne $path) {
        Test-ArtifactHash $Label $path $hash
    }
}

function Invoke-BoundValidator(
    [string]$Label,
    [string]$RelativePath,
    [string[]]$Arguments = @()
) {
    if (!$RelativePath) { return }
    $absolutePath = Join-Path $repoRoot ($RelativePath -replace '/', '\')
    if (!(Test-Path -LiteralPath $absolutePath -PathType Leaf)) {
        $errors.Add("$Label validator missing: $RelativePath")
        return
    }
    $powershellHost = (Get-Process -Id $PID).Path
    $output = & $powershellHost -NoProfile -ExecutionPolicy Bypass -File $absolutePath @Arguments 2>&1
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        $tail = ($output | Select-Object -Last 5) -join ' | '
        $errors.Add("$Label validator failed with exit $exitCode`: $tail")
        return
    }
    $checked.Add("validator_run:$Label")
}

if ($raw -notmatch '(?m)^overall_status:\s+FORMAL_RELEASE_BLOCKED\s*$') {
    $errors.Add('overall_status must remain FORMAL_RELEASE_BLOCKED until every release gate closes')
}

$selfValidation = Get-Section 'manifest_validation'
Test-ArtifactHash 'proof_manifest_validator' (Get-Field $selfValidation 'validator') `
    (Get-Field $selfValidation 'validator_sha256')
Test-ArtifactHash 'formal_identifier_validator' `
    (Get-Field $selfValidation 'identifier_validator') `
    (Get-Field $selfValidation 'identifier_validator_sha256')

$claim = Get-Section 'claim_register'
Test-ArtifactHash 'claim_register' (Get-Field $claim 'file') (Get-Field $claim 'sha256')
Test-ArtifactHash 'claim_validator' (Get-Field $claim 'validator') (Get-Field $claim 'validator_sha256')

$assumptions = Get-Section 'assumption_register'
Test-ArtifactHash 'assumption_register' (Get-Field $assumptions 'file') (Get-Field $assumptions 'sha256')

$traceability = Get-Section 'source_traceability'
Test-ArtifactHash 'detailed_anchor' (Get-Field $traceability 'detailed_anchor_file') `
    (Get-Field $traceability 'detailed_anchor_sha256')
Test-ArtifactHash 'complete_path_index' (Get-Field $traceability 'complete_path_index') `
    (Get-Field $traceability 'complete_path_index_sha256')
Test-ArtifactHash 'complete_path_generator' (Get-Field $traceability 'coverage_generator') `
    (Get-Field $traceability 'coverage_generator_sha256')
Test-ArtifactHash 'completeness_index' (Get-Field $traceability 'completeness_index') `
    (Get-Field $traceability 'completeness_index_sha256')
Test-ArtifactHash 'source_map_validator' (Get-Field $traceability 'validator') `
    (Get-Field $traceability 'validator_sha256')
if (
    (Get-Field $traceability 'mapped_claims') -ne '83' -or
    (Get-Field $traceability 'catalog_footprint_pairs') -ne '403' -or
    (Get-Field $traceability 'syntactic_anchors') -ne '3251'
) {
    $errors.Add('source traceability must retain 83 claims, 403 catalog pairs, and 3251 anchors')
}

$boundary = Get-Section 'candidate_boundary'
Test-ArtifactHash 'candidate_source_manifest' (Get-Field $boundary 'source_manifest_file') `
    (Get-Field $boundary 'source_manifest_sha256')
Test-ArtifactHash 'candidate_source_manifest_generator' `
    (Get-Field $boundary 'source_manifest_generator') `
    (Get-Field $boundary 'source_manifest_generator_sha256')
Test-ArtifactHash 'toolchain_lock' (Get-Field $boundary 'toolchain_lock') `
    (Get-Field $boundary 'toolchain_lock_sha256')

$modelEvidence = Get-Section 'model_evidence_root'
Test-ArtifactHash 'model_evidence_manifest' (Get-Field $modelEvidence 'artifact') `
    (Get-Field $modelEvidence 'sha256')
Test-ArtifactHash 'model_evidence_validator' (Get-Field $modelEvidence 'validator') `
    (Get-Field $modelEvidence 'validator_sha256')

$independentAudit = Get-Section 'independent_audit'
$independentAuditPath = Get-Field $independentAudit 'artifact'
Test-ArtifactHash 'independent_formal_audit' $independentAuditPath `
    (Get-Field $independentAudit 'sha256')
if ($independentAuditPath) {
    $absoluteAuditPath = Join-Path $repoRoot ($independentAuditPath -replace '/', '\')
    if (Test-Path -LiteralPath $absoluteAuditPath -PathType Leaf) {
        $auditRaw = [System.IO.File]::ReadAllText($absoluteAuditPath)
        if ($auditRaw -notmatch 'Decision:\s*\*\*FORMAL RELEASE BLOCKED\*\*') {
            $errors.Add('independent audit must retain the FORMAL RELEASE BLOCKED decision')
        }
        if ($auditRaw -notmatch 'all 83 full claims explicitly `OPEN`') {
            $errors.Add('independent audit must retain all 83 full claims as OPEN')
        }
        if ($auditRaw -match '(?i)proof-manifest(?:\.yaml)?\s+(?:sha-?256|hash)\s*[:=]') {
            $errors.Add('independent audit must not hash-claim the proof manifest (one-way binding)')
        }
    }
}

$remediationReview = Get-Section 'validator_remediation_review'
$remediationReviewPath = Get-Field $remediationReview 'artifact'
Test-ArtifactHash 'validator_remediation_review' $remediationReviewPath `
    (Get-Field $remediationReview 'sha256')
if ($remediationReviewPath) {
    $absoluteRemediationPath = Join-Path $repoRoot ($remediationReviewPath -replace '/', '\')
    if (Test-Path -LiteralPath $absoluteRemediationPath -PathType Leaf) {
        $remediationRaw = [System.IO.File]::ReadAllText($absoluteRemediationPath)
        if ($remediationRaw -notmatch 'Targeted remediation verdict:\s*\*\*PASS\*\*') {
            $errors.Add('validator remediation review must retain the targeted PASS verdict')
        }
        if ($remediationRaw -notmatch 'ATP formal-release verdict:\s*\*\*FORMAL RELEASE BLOCKED\*\*') {
            $errors.Add('validator remediation review must retain FORMAL RELEASE BLOCKED')
        }
        if ($remediationRaw -notmatch 'all 83 full claims as `OPEN`') {
            $errors.Add('validator remediation review must retain all 83 full claims as OPEN')
        }
        if ($remediationRaw -match '(?i)proof-manifest(?:\.yaml)?\s+(?:sha-?256|hash)\s*[:=]') {
            $errors.Add('validator remediation review must not hash-claim the proof manifest')
        }
    }
}

$semanticBaseline = Get-Section 'semantic_footprint_baseline_review'
Test-ArtifactHash 'semantic_footprint_baseline_review' `
    (Get-Field $semanticBaseline 'artifact') (Get-Field $semanticBaseline 'sha256')
Test-ArtifactHash 'semantic_footprint_baseline_checksum' `
    (Get-Field $semanticBaseline 'checksum') (Get-Field $semanticBaseline 'checksum_sha256')
Test-ArtifactHash 'semantic_footprint_baseline_validator' `
    (Get-Field $semanticBaseline 'validator') (Get-Field $semanticBaseline 'validator_sha256')
Test-ArtifactHash 'semantic_footprint_baseline_readme' `
    (Get-Field $semanticBaseline 'readme') (Get-Field $semanticBaseline 'readme_sha256')
if (
    (Get-Field $semanticBaseline 'full_claims') -ne 'OPEN_83_OF_83' -or
    (Get-Field $semanticBaseline 'validation_mode') -ne `
        'HASH_BOUND_BASELINE_SUPERSEDED_BY_APPLIED_REPAIR_NOT_REEXECUTED'
) {
    $errors.Add('semantic footprint baseline must remain historical, hash-bound, and all 83 claims OPEN')
}

$semanticProposal = Get-Section 'semantic_footprint_repair_v1_proposal'
foreach ($pair in @(
    @{ Path = 'artifact'; Hash = 'sha256'; Label = 'semantic_repair_v1_proposal' },
    @{ Path = 'patch_plan'; Hash = 'patch_plan_sha256'; Label = 'semantic_repair_v1_patch_plan' },
    @{ Path = 'preview'; Hash = 'preview_sha256'; Label = 'semantic_repair_v1_preview' },
    @{ Path = 'worklist'; Hash = 'worklist_sha256'; Label = 'semantic_repair_v1_worklist' },
    @{ Path = 'checksum'; Hash = 'checksum_sha256'; Label = 'semantic_repair_v1_checksum' },
    @{ Path = 'validator'; Hash = 'validator_sha256'; Label = 'semantic_repair_v1_validator' },
    @{ Path = 'readme'; Hash = 'readme_sha256'; Label = 'semantic_repair_v1_readme' }
)) {
    Test-ArtifactHash $pair.Label (Get-Field $semanticProposal $pair.Path) `
        (Get-Field $semanticProposal $pair.Hash)
}
if (
    (Get-Field $semanticProposal 'full_claims') -ne 'OPEN_83_OF_83' -or
    (Get-Field $semanticProposal 'validation_mode') -ne `
        'HASH_BOUND_HISTORICAL_PROPOSAL_NOT_REEXECUTED_AFTER_APPLICATION'
) {
    $errors.Add('semantic repair v1 proposal must remain historical, hash-bound, and all claims OPEN')
}

$semanticAudit = Get-Section 'semantic_footprint_repair_v1_independent_audit'
foreach ($pair in @(
    @{ Path = 'artifact'; Hash = 'sha256'; Label = 'semantic_repair_v1_audit' },
    @{ Path = 'critical_review'; Hash = 'critical_review_sha256'; Label = 'semantic_repair_v1_critical_review' },
    @{ Path = 'inherited_review'; Hash = 'inherited_review_sha256'; Label = 'semantic_repair_v1_inherited_review' },
    @{ Path = 'checksum'; Hash = 'checksum_sha256'; Label = 'semantic_repair_v1_audit_checksum' },
    @{ Path = 'validator'; Hash = 'validator_sha256'; Label = 'semantic_repair_v1_audit_validator' }
)) {
    Test-ArtifactHash $pair.Label (Get-Field $semanticAudit $pair.Path) `
        (Get-Field $semanticAudit $pair.Hash)
}
if (
    (Get-Field $semanticAudit 'full_claims') -ne 'OPEN_83_OF_83' -or
    (Get-Field $semanticAudit 'validation_mode') -ne `
        'HASH_BOUND_PRE_APPLICATION_AUDIT_NOT_REEXECUTED_AFTER_APPLICATION'
) {
    $errors.Add('semantic repair v1 audit must remain historical, hash-bound, and all claims OPEN')
}

$semanticApplied = Get-Section 'semantic_footprint_repair_v1_applied_review'
foreach ($pair in @(
    @{ Path = 'artifact'; Hash = 'sha256'; Label = 'semantic_repair_v1_applied_checksum' },
    @{ Path = 'readme'; Hash = 'readme_sha256'; Label = 'semantic_repair_v1_applied_readme' },
    @{ Path = 'validator'; Hash = 'validator_sha256'; Label = 'semantic_repair_v1_applied_validator' }
)) {
    Test-ArtifactHash $pair.Label (Get-Field $semanticApplied $pair.Path) `
        (Get-Field $semanticApplied $pair.Hash)
}
if (
    (Get-Field $semanticApplied 'independent_semantic_reproduction') -ne 'OPEN' -or
    (Get-Field $semanticApplied 'source_refinement') -ne 'OPEN' -or
    (Get-Field $semanticApplied 'full_claims') -ne 'OPEN_83_OF_83'
) {
    $errors.Add('applied semantic repair cannot close independent semantics, refinement, or a full claim')
}

$refinement = Get-Section 'refinement_inventory'
foreach ($pair in @(
    @{ Path = 'entrypoints'; Hash = 'entrypoints_sha256'; Label = 'refinement_entrypoints' },
    @{ Path = 'alpha_map'; Hash = 'alpha_map_sha256'; Label = 'refinement_alpha_map' },
    @{ Path = 'trace_obligations'; Hash = 'trace_obligations_sha256'; Label = 'refinement_trace_obligations' },
    @{ Path = 'scope_exceptions'; Hash = 'scope_exceptions_sha256'; Label = 'refinement_scope_exceptions' },
    @{ Path = 'validator'; Hash = 'validator_sha256'; Label = 'refinement_validator' },
    @{ Path = 'readme'; Hash = 'readme_sha256'; Label = 'refinement_readme' }
)) {
    Test-ArtifactHash $pair.Label (Get-Field $refinement $pair.Path) `
        (Get-Field $refinement $pair.Hash)
}
if (
    (Get-Field $refinement 'label') -ne 'CONDITIONAL_PASS_INVENTORY_ONLY' -or
    (Get-Field $refinement 'r1_forward_simulation') -ne 'OPEN' -or
    (Get-Field $refinement 'r2_revert_stutter') -ne 'OPEN' -or
    (Get-Field $refinement 'r3_observation_preservation') -ne 'OPEN' -or
    (Get-Field $refinement 'full_claim_gate') -ne 'OPEN_INVENTORY_IS_NOT_REFINEMENT_PROOF'
) {
    $errors.Add('refinement inventory must remain conditional inventory-only with R1/R2/R3 OPEN')
}

$lanePattern = '(?ms)^  - lane:\s*(?<lane>\S+)\s*\r?\n(?<body>.*?)(?=^  - lane:|^release_linkage:)'
$lanes = [regex]::Matches($raw, $lanePattern)
if ($lanes.Count -lt 1) { $errors.Add('proof_lanes could not be parsed') }
foreach ($laneMatch in $lanes) {
    $lane = $laneMatch.Groups['lane'].Value
    $body = $laneMatch.Groups['body'].Value
    $artifact = Get-Field $body 'artifact' $false
    $hash = Get-Field $body 'sha256' $false
    $label = Get-Field $body 'label'
    if ($null -eq $artifact -and $null -ne $hash) {
        $errors.Add("proof lane $lane has sha256 without an artifact")
    } elseif ($null -ne $artifact -and $null -eq $hash) {
        if ($label -notin @('IN_PROGRESS', 'BLOCKED')) {
            $errors.Add("proof lane $lane has an unbound artifact but is not IN_PROGRESS/BLOCKED")
        } else {
            $openPath = Join-Path $repoRoot ($artifact -replace '/', '\')
            if (!(Test-Path -LiteralPath $openPath)) {
                $errors.Add("open proof lane $lane path is missing: $artifact")
            }
        }
    } elseif ($null -ne $artifact) {
        Test-ArtifactHash "proof_lane:$lane" $artifact $hash
    }
    $claimMap = Get-Field $body 'claim_map' $false
    $claimMapHash = Get-Field $body 'claim_map_sha256' $false
    if (($null -eq $claimMap) -xor ($null -eq $claimMapHash)) {
        $errors.Add("proof lane $lane has an incomplete claim-map hash binding")
    } elseif ($null -ne $claimMap) {
        Test-ArtifactHash "proof_lane_claim_map:$lane" $claimMap $claimMapHash
    }
    $claimMapValidator = Get-Field $body 'claim_map_validator' $false
    $claimMapValidatorHash = Get-Field $body 'claim_map_validator_sha256' $false
    if (($null -eq $claimMapValidator) -xor ($null -eq $claimMapValidatorHash)) {
        $errors.Add("proof lane $lane has an incomplete claim-map validator hash binding")
    } elseif ($null -ne $claimMapValidator) {
        Test-ArtifactHash "proof_lane_claim_map_validator:$lane" `
            $claimMapValidator $claimMapValidatorHash
    }
    Test-OptionalArtifactPair $body 'normalized_artifact' 'normalized_artifact_sha256' `
        "proof_lane_normalized:$lane"
    Test-OptionalArtifactPair $body 'evidence_validator' 'evidence_validator_sha256' `
        "proof_lane_evidence_validator:$lane"
    Test-OptionalArtifactPair $body 'sensitivity_artifact' 'sensitivity_artifact_sha256' `
        "proof_lane_sensitivity:$lane"
    Test-OptionalArtifactPair $body 'sensitivity_validator' 'sensitivity_validator_sha256' `
        "proof_lane_sensitivity_validator:$lane"
    Test-OptionalArtifactPair $body 'checksum' 'checksum_sha256' `
        "proof_lane_checksum:$lane"
    Test-OptionalArtifactPair $body 'checksum_validator' 'checksum_validator_sha256' `
        "proof_lane_checksum_validator:$lane"
    Test-OptionalArtifactPair $body 'replay_validator' 'replay_validator_sha256' `
        "proof_lane_replay_validator:$lane"
    Test-OptionalArtifactPair $body 'build_info_helper' 'build_info_helper_sha256' `
        "proof_lane_build_info_helper:$lane"
    Test-OptionalArtifactPair $body 'readme' 'readme_sha256' `
        "proof_lane_readme:$lane"
    if ($lane -eq 'halmos_production_import_scoped_source_proofs') {
        if (
            (Get-Field $body 'validation_mode') -ne `
                'HISTORICAL_HASH_BOUND_PRE_SEMANTIC_FOOTPRINT_REPAIR_NOT_REEXECUTED' -or
            (Get-Field $body 'catalog_compatibility') -ne `
                'PREDATES_REPAIR_V1_CURRENT_CATALOG_403_PAIRS'
        ) {
            $errors.Add('primary Halmos evidence must retain its explicit pre-repair historical scope')
        }
    }
    if ($lane -eq 'halmos_peripheral_module_scoped_source_checks') {
        if (
            (Get-Field $body 'validation_mode') -ne `
                'HASH_BOUND_PRIOR_MANUAL_AUDIT_PASS_CURRENT_REPLAY_NOT_RUN' -or
            (Get-Field $body 'current_replay_status') -ne `
                'NOT_REPLAYED_DOCKER_DAEMON_UNAVAILABLE'
        ) {
            $errors.Add('peripheral Halmos evidence must retain explicit daemon-unavailable replay status')
        }
    }
}

$release = Get-Section 'release_linkage' '^release_gates:'
$artifactLink = [regex]::Match(
    $release,
    '(?ms)^\s*artifact_link:\s*(?<body>.*?)(?=^\s*deployment_instance:)'
)
$deployment = [regex]::Match(
    $release,
    '(?ms)^\s*deployment_instance:\s*(?<body>.*)\z'
)
if (!$artifactLink.Success -or !$deployment.Success) {
    $errors.Add('release_linkage sub-sections could not be parsed')
} else {
    $artifactBody = $artifactLink.Groups['body'].Value
    Test-ArtifactHash 'release_artifact_link' (Get-Field $artifactBody 'artifact') `
        (Get-Field $artifactBody 'sha256')
    Test-ArtifactHash 'release_artifact_link_validator' (Get-Field $artifactBody 'validator') `
        (Get-Field $artifactBody 'validator_sha256')
    Test-ArtifactHash 'release_artifact_link_checksum' (Get-Field $artifactBody 'checksum') `
        (Get-Field $artifactBody 'checksum_sha256')
    $deploymentBody = $deployment.Groups['body'].Value
    Test-ArtifactHash 'deployment_readback' (Get-Field $deploymentBody 'artifact') `
        (Get-Field $deploymentBody 'sha256')
    Test-ArtifactHash 'deployment_readback_verifier' (Get-Field $deploymentBody 'validator') `
        (Get-Field $deploymentBody 'validator_sha256')
    Test-ArtifactHash 'deployment_readback_evidence' (Get-Field $deploymentBody 'evidence') `
        (Get-Field $deploymentBody 'evidence_sha256')
}

if ($errors.Count -eq 0) {
    Invoke-BoundValidator 'property_catalog' (Get-Field $claim 'validator')
    Invoke-BoundValidator 'formal_identifiers' (Get-Field $selfValidation 'identifier_validator')
    Invoke-BoundValidator 'source_map' (Get-Field $traceability 'validator')
    Invoke-BoundValidator 'candidate_source_manifest' `
        (Get-Field $boundary 'source_manifest_generator') @('-Verify')
    Invoke-BoundValidator 'model_evidence' (Get-Field $modelEvidence 'validator')
    Invoke-BoundValidator 'semantic_footprint_repair_v1_applied' `
        (Get-Field $semanticApplied 'validator')
    Invoke-BoundValidator 'refinement_inventory' (Get-Field $refinement 'validator')

    foreach ($laneMatch in $lanes) {
        $lane = $laneMatch.Groups['lane'].Value
        $body = $laneMatch.Groups['body'].Value
        foreach ($field in @(
            'claim_map_validator',
            'evidence_validator',
            'sensitivity_validator',
            'checksum_validator'
        )) {
            $validatorPath = Get-Field $body $field $false
            if ($null -ne $validatorPath) {
                if (
                    $lane -eq 'halmos_production_import_scoped_source_proofs' -and
                    $field -eq 'claim_map_validator'
                ) {
                    $checked.Add("historical_not_run:$lane/$field")
                } elseif (
                    $lane -eq 'halmos_peripheral_module_scoped_source_checks' -and
                    $field -eq 'claim_map_validator'
                ) {
                    $checked.Add("daemon_unavailable_not_run:$lane/$field")
                } else {
                    Invoke-BoundValidator "$lane/$field" $validatorPath
                }
            }
        }
    }

    if ($artifactLink.Success) {
        Invoke-BoundValidator 'runtime_link' `
            (Get-Field $artifactLink.Groups['body'].Value 'validator') @('-Verify')
    }
}

if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output "PROOF_MANIFEST_OK artifacts=$($checked.Count) lanes=$($lanes.Count) status=FORMAL_RELEASE_BLOCKED"
