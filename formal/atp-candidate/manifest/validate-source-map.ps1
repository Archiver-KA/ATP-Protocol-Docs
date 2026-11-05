[CmdletBinding()]
param(
    [switch]$RefreshCompletenessIndex
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$manifestDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $manifestDir "..\..\..")).Path
$catalogPath = Join-Path $manifestDir "property-catalog.yaml"
$anchorPath = Join-Path $manifestDir "source-map.csv"
$coveragePath = Join-Path $manifestDir "source-coverage.csv"
$indexPath = Join-Path $manifestDir "source-map-completeness.csv"
$coverageGenerator = Join-Path $manifestDir "generate-source-coverage.ps1"

& $coverageGenerator -Verify | Out-Null

$catalog = Get-Content -Raw -LiteralPath $catalogPath
$catalogMatches = @([regex]::Matches(
        $catalog,
        '(?m)^\s*- \{id: (?<id>[^,]+),(?<body>.+)\}$'
    ))
$catalogIds = @($catalogMatches | ForEach-Object { $_.Groups['id'].Value })
$catalogFootprints = @{}
foreach ($match in $catalogMatches) {
    $id = $match.Groups['id'].Value
    $body = $match.Groups['body'].Value
    $footprintMatch = [regex]::Match($body, 'source_footprint: \[(?<values>[^\]]*)\]')
    if (-not $footprintMatch.Success) {
        throw "Cannot parse source footprint for $id"
    }
    $catalogFootprints[$id] = @(($footprintMatch.Groups['values'].Value -split ',') |
        ForEach-Object { $_.Trim() } | Where-Object { $_ })
}

$anchors = @(Import-Csv -LiteralPath $anchorPath)
$coverage = @(Import-Csv -LiteralPath $coveragePath)
$errors = [System.Collections.Generic.List[string]]::new()

$requiredColumns = @(
    'property_id',
    'source_path',
    'lines',
    'functions_or_storage',
    'anchor_scope',
    'justification',
    'proof_lane',
    'status'
)
$actualColumns = if ($anchors.Count -eq 0) { @() } else { @($anchors[0].PSObject.Properties.Name) }
if (($requiredColumns -join '|') -ne ($actualColumns -join '|')) {
    $errors.Add("source-map.csv columns must exactly equal: $($requiredColumns -join ',')")
}

$uniqueCatalogIds = @($catalogIds | Sort-Object -Unique)
if ($uniqueCatalogIds.Count -ne 83 -or $catalogIds.Count -ne 83) {
    $errors.Add("catalog must contain exactly 83 unique claims")
}
if (@($coverage.property_id | Sort-Object -Unique).Count -ne 83) {
    $errors.Add("source-coverage.csv does not cover all 83 claims")
}
if ($coverage.Count -ne 403) {
    $errors.Add("source-coverage.csv must contain the exact repaired 403 catalog footprint pairs")
}

$expectedPairs = @($coverage | ForEach-Object { "$($_.property_id)|$($_.source_path)" })
$actualPairs = @($anchors | ForEach-Object { "$($_.property_id)|$($_.source_path)" })
$duplicateCoveragePairs = @($expectedPairs | Group-Object | Where-Object Count -ne 1)
foreach ($duplicate in $duplicateCoveragePairs) {
    $errors.Add("source-coverage key must occur exactly once: $($duplicate.Name) count=$($duplicate.Count)")
}
$duplicatePairs = @($actualPairs | Group-Object | Where-Object Count -ne 1)
foreach ($duplicate in $duplicatePairs) {
    $errors.Add("source-map key must occur exactly once: $($duplicate.Name) count=$($duplicate.Count)")
}
foreach ($pair in $expectedPairs | Where-Object { $_ -notin $actualPairs }) {
    $errors.Add("missing catalog footprint anchor: $pair")
}
foreach ($pair in $actualPairs | Where-Object { $_ -notin $expectedPairs }) {
    $errors.Add("unexpected source-map anchor outside catalog footprint: $pair")
}
if ($anchors.Count -ne $coverage.Count) {
    $errors.Add("source-map row count $($anchors.Count) differs from exact coverage derivative $($coverage.Count)")
}

$sourceCache = @{}
function Get-SourceLines([string]$relativePath) {
    if (-not $sourceCache.ContainsKey($relativePath)) {
        $candidate = Join-Path $repoRoot ($relativePath -replace '/', '\')
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            return $null
        }
        $resolved = (Resolve-Path -LiteralPath $candidate).Path
        $rootPrefix = $repoRoot.TrimEnd('\') + '\'
        if (-not $resolved.StartsWith($rootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
            return $null
        }
        $sourceCache[$relativePath] = @(Get-Content -LiteralPath $resolved)
    }
    return $sourceCache[$relativePath]
}

function Parse-LineSet([string]$lineSpec, [int]$lineCount, [string]$key) {
    $covered = [System.Collections.Generic.HashSet[int]]::new()
    if ($lineSpec -notmatch '^\d+(?:-\d+)?(?:;\d+(?:-\d+)?)*$') {
        $script:errors.Add("invalid line specification for ${key}: $lineSpec")
        return $covered
    }
    $previousEnd = 0
    foreach ($segment in $lineSpec -split ';') {
        $parts = $segment -split '-'
        $start = [int]$parts[0]
        $end = if ($parts.Count -eq 2) { [int]$parts[1] } else { $start }
        if ($start -lt 1 -or $end -lt $start -or $end -gt $lineCount) {
            $script:errors.Add("out-of-bounds line range for ${key}: $segment line_count=$lineCount")
            continue
        }
        if ($start -le $previousEnd) {
            $script:errors.Add("line ranges must be sorted and non-overlapping for ${key}: $lineSpec")
        }
        foreach ($lineNumber in $start..$end) {
            [void]$covered.Add($lineNumber)
        }
        $previousEnd = $end
    }
    return $covered
}

function Find-DeclarationLines(
    [string[]]$sourceLines,
    [string]$kind,
    [string]$name
) {
    $escaped = [regex]::Escape($name)
    $declarationMatches = [System.Collections.Generic.List[int]]::new()
    $braceDepth = 0
    for ($index = 0; $index -lt $sourceLines.Count; $index++) {
        $line = $sourceLines[$index]
        $isMatch = switch ($kind) {
            'function' { $braceDepth -eq 1 -and $line -match "\bfunction\s+$escaped\s*\(" }
            'modifier' { $braceDepth -eq 1 -and $line -match "\bmodifier\s+$escaped\s*\(" }
            'constant' { $line -match "\bconstant\s+$escaped\b" }
            'type' { $line -match "\b(?:enum|struct|library)\s+$escaped\b" }
            'storage' {
                $braceDepth -eq 1 -and (
                    ($line -match "^\s*(?:mapping\b.*|(?:address|bool|string|bytes(?:\d+)?|u?int(?:\d+)?|I[A-Za-z0-9_<>]*)\b.*)\b$escaped\b") -or
                        ($line -match "^\s*$escaped\s*;")
                )
            }
            default { $false }
        }
        if ($isMatch) {
            $declarationMatches.Add($index + 1)
        }
        $codeOnly = $line -replace '//.*$', ''
        $braceDepth += ([regex]::Matches($codeOnly, '\{')).Count
        $braceDepth -= ([regex]::Matches($codeOnly, '\}')).Count
    }
    return @($declarationMatches)
}

$totalAnchorTokens = 0
foreach ($row in $anchors) {
    $key = "$($row.property_id)|$($row.source_path)"
    if ($row.property_id -notin $catalogIds) {
        $errors.Add("anchor references unknown claim: $key")
        continue
    }
    if ($row.source_path -notin $catalogFootprints[$row.property_id]) {
        $errors.Add("anchor path is not in the claim source_footprint: $key")
    }
    if ($row.status -ne 'OPEN') {
        $errors.Add("full claim gate must remain OPEN: $key status=$($row.status)")
    }
    if ($row.proof_lane -ne 'SOURCE_LINK_ONLY') {
        $errors.Add("proof_lane must be SOURCE_LINK_ONLY: $key")
    }
    if ([string]::IsNullOrWhiteSpace($row.justification)) {
        $errors.Add("anchor justification is missing: $key")
    }
    if ($row.anchor_scope -notin @('SOURCE_SYMBOLS', 'ABSTRACT_ONLY')) {
        $errors.Add("unsupported anchor_scope for ${key}: $($row.anchor_scope)")
        continue
    }

    if ($row.anchor_scope -eq 'ABSTRACT_ONLY') {
        if ($row.lines -ne 'N/A' -or -not [string]::IsNullOrWhiteSpace($row.functions_or_storage)) {
            $errors.Add("ABSTRACT_ONLY rows require lines=N/A and no source symbols: $key")
        }
        if ($row.source_path -notlike 'formal/*' -or $row.justification.Length -lt 24) {
            $errors.Add("ABSTRACT_ONLY row lacks a formal path or adequate justification: $key")
        }
        continue
    }

    $sourceLines = Get-SourceLines $row.source_path
    if ($null -eq $sourceLines) {
        $errors.Add("source path is missing or escapes repository root: $key")
        continue
    }
    $coveredLines = Parse-LineSet $row.lines $sourceLines.Count $key
    $tokens = @($row.functions_or_storage -split ';' | Where-Object { $_ })
    if ($tokens.Count -eq 0) {
        $errors.Add("SOURCE_SYMBOLS row has no anchor tokens: $key")
        continue
    }
    $totalAnchorTokens += $tokens.Count
    $duplicates = @($tokens | Group-Object | Where-Object Count -ne 1)
    foreach ($duplicate in $duplicates) {
        $errors.Add("duplicate anchor token for ${key}: $($duplicate.Name)")
    }
    foreach ($token in $tokens) {
        if ($token -notmatch '^(?<kind>function|storage|constant|type|modifier):(?<name>[A-Za-z_][A-Za-z0-9_]*)$') {
            $errors.Add("malformed source symbol for ${key}: $token")
            continue
        }
        $kind = $Matches['kind']
        $name = $Matches['name']
        $declarationLines = @(Find-DeclarationLines $sourceLines $kind $name)
        if ($declarationLines.Count -eq 0) {
            $errors.Add("unresolved $kind anchor for ${key}: $name")
            continue
        }
        if (@($declarationLines | Where-Object { $coveredLines.Contains($_) }).Count -eq 0) {
            $errors.Add(
                "anchor declaration is outside recorded lines for ${key}: ${kind}:$name declarations=$($declarationLines -join ';')"
            )
        }
    }
}

$indexRows = foreach ($id in $catalogIds | Sort-Object) {
    $claimAnchors = @($anchors | Where-Object property_id -eq $id)
    $claimCoverage = @($coverage | Where-Object property_id -eq $id)
    $claimTokens = @($claimAnchors | ForEach-Object {
            @($_.functions_or_storage -split ';' | Where-Object { $_ })
        })
    [pscustomobject][ordered]@{
        property_id = $id
        mapping_kind = 'COMPLETE_CATALOG_FOOTPRINT_ANCHORS_OPEN'
        anchor_rows = [string]$claimAnchors.Count
        source_paths = (@($claimAnchors.source_path | Sort-Object -Unique) -join ';')
        anchor_tokens = [string]$claimTokens.Count
        gate_status = 'OPEN_FULL_FORMAL_PROOF_AND_INDEPENDENT_REVIEW'
    }
    if ($claimAnchors.Count -ne $claimCoverage.Count) {
        $errors.Add(
            "claim footprint anchor count mismatch for ${id}: anchors=$($claimAnchors.Count) coverage=$($claimCoverage.Count)"
        )
    }
}

if ($RefreshCompletenessIndex) {
    if ($errors.Count -eq 0) {
        $indexRows | Export-Csv -NoTypeInformation -Encoding utf8 -LiteralPath $indexPath
    }
} elseif (-not (Test-Path -LiteralPath $indexPath -PathType Leaf)) {
    $errors.Add("source-map-completeness.csv is missing; run with -RefreshCompletenessIndex")
} else {
    $recorded = @(Import-Csv -LiteralPath $indexPath)
    $expectedJson = @($indexRows) | ConvertTo-Json -Depth 4 -Compress
    $recordedJson = @($recorded) | ConvertTo-Json -Depth 4 -Compress
    if ($expectedJson -ne $recordedJson) {
        $errors.Add("source-map-completeness.csv is stale; refresh it")
    }
}

if ($errors.Count -ne 0) {
    $errors | ForEach-Object { Write-Error $_ }
    exit 1
}

Write-Output (
    "SOURCE_MAP_OK claims=83 rows=$($anchors.Count) anchors=$totalAnchorTokens " +
    "footprint_pairs=$($coverage.Count) full_gates=OPEN"
)
