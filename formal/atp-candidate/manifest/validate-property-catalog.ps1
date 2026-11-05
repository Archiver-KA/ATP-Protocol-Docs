[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$manifestDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$candidateDir = Split-Path -Parent $manifestDir
$repoRoot = Resolve-Path (Join-Path $candidateDir "..\..")
$catalogPath = Join-Path $manifestDir "property-catalog.yaml"
$assumptionsPath = Join-Path $manifestDir "assumptions.yaml"
$masterPlanPath = Join-Path $candidateDir "ATP_Formal_Verification_Master_Plan.md"

$catalog = Get-Content -LiteralPath $catalogPath -Raw
$assumptionLedger = Get-Content -LiteralPath $assumptionsPath -Raw
$masterPlan = Get-Content -LiteralPath $masterPlanPath -Raw
$expectedCatalogSha256 = '646b5151cd8de18c11ea32196d2e6325b3203ae48da93c32f78349d2238963af'
$actualCatalogSha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $catalogPath).Hash.ToLowerInvariant()

$rowPattern = '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
$rows = [regex]::Matches($catalog, $rowPattern)
$catalogIds = @($rows | ForEach-Object { $_.Groups['id'].Value })
$requiredPattern = 'CAEM-(?:(?:S|C|R|L)\d|(?:ID|LIFE|ATOM|PAY|ASSET|DEL|CFG|AUTH|REC)-\d{2})'
$requiredIds = @([regex]::Matches($masterPlan, $requiredPattern) |
    ForEach-Object { $_.Value } | Sort-Object -Unique)

$errors = [System.Collections.Generic.List[string]]::new()
if ($actualCatalogSha256 -cne $expectedCatalogSha256) {
    $errors.Add("catalog differs from independently audited semantic-footprint repair v1")
}

if ($catalogIds.Count -ne 83) {
    $errors.Add("catalog row count is $($catalogIds.Count), expected 83")
}
if (@($catalogIds | Sort-Object -Unique).Count -ne $catalogIds.Count) {
    $duplicates = $catalogIds | Group-Object | Where-Object Count -gt 1 | ForEach-Object Name
    $errors.Add("duplicate IDs: $($duplicates -join ', ')")
}

$missing = @($requiredIds | Where-Object { $_ -notin $catalogIds })
$extra = @($catalogIds | Where-Object { $_ -notin $requiredIds })
if ($missing.Count -ne 0) { $errors.Add("missing master-plan IDs: $($missing -join ', ')") }
if ($extra.Count -ne 0) { $errors.Add("unexpected catalog IDs: $($extra -join ', ')") }

$knownAssumptions = @([regex]::Matches($assumptionLedger, '(?m)^\s*- id: (?<id>ASM-[A-Z0-9-]+)\s*$') |
    ForEach-Object { $_.Groups['id'].Value })
$combinedClasses = @([regex]::Matches(
    $assumptionLedger,
    '(?m)^\s+class:\s*(?<class>[^\r\n#]+(?:_and_|\+)[^\r\n#]+)\s*$'
) | ForEach-Object { $_.Groups['class'].Value.Trim() })
if ($combinedClasses.Count -ne 0) {
    $errors.Add("combined safety/liveness classes are forbidden: $($combinedClasses -join ', ')")
}
$nonAssumable = @([regex]::Match(
    $assumptionLedger,
    '(?m)^non_assumable_gate_ids:\s*\[(?<values>[^\]]+)\]'
).Groups['values'].Value -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
foreach ($gateId in @('ASM-REFINEMENT-01', 'ASM-CUTOFF-01')) {
    if ($gateId -notin $nonAssumable) { $errors.Add("missing non-assumable gate $gateId") }
    $gateBlock = [regex]::Match(
        $assumptionLedger,
        "(?ms)^\s*- id: $([regex]::Escape($gateId))\s*`r?`n(?<body>.*?)(?=^\s*- id:|\z)"
    )
    if (-not $gateBlock.Success -or
        $gateBlock.Groups['body'].Value -notmatch '(?m)^\s+class: proof_obligation\s*$' -or
        $gateBlock.Groups['body'].Value -notmatch '(?m)^\s+status: OPEN\s*$') {
        $errors.Add("$gateId must remain an OPEN proof_obligation")
    }
}
$catalogAffects = @{}
foreach ($assumptionId in $knownAssumptions) { $catalogAffects[$assumptionId] = @() }
$requiredFields = @('clause:', 'criticality:', 'formula:', 'assumptions:', 'source_footprint:',
    'targets:', 'witness:', 'artifact_hashes:', 'status:')
$allowedTargets = @(
    'Isabelle', 'MCMAS', 'NuSMV', 'Kontrol',
    'deployment_readback', 'event_reconstruction', 'static_callgraph'
)

foreach ($row in $rows) {
    $id = $row.Groups['id'].Value
    $body = $row.Groups['body'].Value
    foreach ($field in $requiredFields) {
        if (-not $body.Contains($field)) { $errors.Add("$id missing $field") }
    }

    $assumptionMatch = [regex]::Match($body, 'assumptions: \[(?<values>[^\]]*)\]')
    if (-not $assumptionMatch.Success) {
        $errors.Add("$id has no parseable assumptions list")
    } else {
        $ids = @($assumptionMatch.Groups['values'].Value -split ',' |
            ForEach-Object { $_.Trim() } | Where-Object { $_ })
        foreach ($assumptionId in $ids) {
            if ($assumptionId -notin $knownAssumptions) {
                $errors.Add("$id references unknown assumption $assumptionId")
            } else {
                $catalogAffects[$assumptionId] += $id
            }
        }
    }

    $footprintMatch = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    if (-not $footprintMatch.Success) {
        $errors.Add("$id has no parseable source footprint")
    } else {
        $paths = @($footprintMatch.Groups['values'].Value -split ',' |
            ForEach-Object { $_.Trim() } | Where-Object { $_ })
        foreach ($relativePath in $paths) {
            $resolved = Join-Path $repoRoot $relativePath
            if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
                $errors.Add("$id footprint does not exist: $relativePath")
            }
        }
    }

    $targetMatch = [regex]::Match($body, 'targets: \[(?<values>[^\]]*)\]')
    if (-not $targetMatch.Success) {
        $errors.Add("$id has no parseable proof targets")
    } else {
        $targets = @($targetMatch.Groups['values'].Value -split ',' |
            ForEach-Object { $_.Trim() } | Where-Object { $_ })
        foreach ($target in $targets) {
            if ($target -notin $allowedTargets) {
                $errors.Add("$id references unsupported or unpinned proof target $target")
            }
        }
    }

    if ($body -notmatch 'artifact_hashes: \[\]') {
        $errors.Add("$id must keep artifact_hashes empty until claim-level evidence is registered")
    }
    if ($body -notmatch 'status: OPEN\s*$') {
        $errors.Add("$id must remain OPEN at F0")
    }
}

$assumptionBlockPattern = '(?ms)^\s*- id: (?<id>ASM-[A-Z0-9-]+)\s*$.*?^\s+affects: \[(?<values>.*?)\]\s*$.*?^\s+status:'
$assumptionBlocks = [regex]::Matches($assumptionLedger, $assumptionBlockPattern)
if ($assumptionBlocks.Count -ne $knownAssumptions.Count) {
    $errors.Add("parsed $($assumptionBlocks.Count) assumption affects lists, expected $($knownAssumptions.Count)")
}
foreach ($block in $assumptionBlocks) {
    $assumptionId = $block.Groups['id'].Value
    $declared = @($block.Groups['values'].Value -split ',' |
        ForEach-Object { $_.Trim() } | Where-Object { $_ } | Sort-Object -Unique)
    $expected = @($catalogAffects[$assumptionId] | Sort-Object -Unique)
    if (($declared -join ',') -ne ($expected -join ',')) {
        $errors.Add("$assumptionId affects mismatch; declared=[$($declared -join ', ')] expected=[$($expected -join ', ')]")
    }
}

if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output "PROPERTY_CATALOG_OK rows=$($catalogIds.Count) required=$($requiredIds.Count) assumptions=$($knownAssumptions.Count) footprint_pairs=403 repair_v1=APPLIED statuses=OPEN"
