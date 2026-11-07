# Runs the BH PoC suite in an isolated Foundry project that compiles only the PoC files and the
# production sources they import (not the whole test tree). Production files are copied, never
# edited; their SHA-256 values are recorded before and after. Usage, from the repository root:
#   powershell -ExecutionPolicy Bypass -File audit/bughunter-2026-11-06/run_poc.ps1
param(
    [string]$Match = 'BH0'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$work = Join-Path $root ".audit-runs\bughunter-20261106\poc-$stamp"
$evidence = Join-Path $PSScriptRoot "runs\$stamp"
New-Item -ItemType Directory -Force -Path $work, $evidence | Out-Null

function Get-SourceHashes {
    Get-ChildItem -Recurse -File (Join-Path $root 'src') -Filter *.sol | Sort-Object FullName |
        ForEach-Object {
            [pscustomobject]@{
                path   = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
                sha256 = (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower()
            }
        }
}

$before = @(Get-SourceHashes)
foreach ($dir in 'src', 'lib') {
    Copy-Item -Recurse -Force (Join-Path $root $dir) (Join-Path $work $dir)
}
New-Item -ItemType Directory -Force -Path (Join-Path $work 'test\settlement\mocks'),
    (Join-Path $work 'audit\bughunter-2026-11-06\poc') | Out-Null
Copy-Item (Join-Path $root 'test\settlement\mocks\MockTokens.sol') (Join-Path $work 'test\settlement\mocks\')
Copy-Item (Join-Path $PSScriptRoot 'poc\*.sol') (Join-Path $work 'audit\bughunter-2026-11-06\poc\')
Copy-Item (Join-Path $root 'remappings.txt') $work

@"
[profile.default]
src = "_empty_src"
test = "audit/bughunter-2026-11-06/poc"
script = "_empty_script"
out = "out"
cache_path = "cache"
libs = ["lib"]
solc_version = "0.8.24"
optimizer = true
optimizer_runs = 500
via_ir = true
evm_version = "cancun"
bytecode_hash = "ipfs"
cbor_metadata = true
auto_detect_remappings = false
"@ | Set-Content -Encoding ascii (Join-Path $work 'foundry.toml')

Push-Location $work
try {
    $started = Get-Date
    $raw = & forge test --match-path "audit/bughunter-2026-11-06/poc/$Match*" -vv 2>&1 | Out-String
    $exit = $LASTEXITCODE
    $seconds = [int]((Get-Date) - $started).TotalSeconds
} finally {
    Pop-Location
}
$after = @(Get-SourceHashes)
$unchanged = (($before | ConvertTo-Json -Compress) -eq ($after | ConvertTo-Json -Compress))

$raw | Set-Content -Encoding utf8 (Join-Path $evidence 'forge-test.log')
Copy-Item (Join-Path $PSScriptRoot 'poc\*.sol') $evidence
[pscustomobject]@{
    schemaVersion            = 1
    startedAtUtc             = $started.ToUniversalTime().ToString('o')
    elapsedSeconds           = $seconds
    forgeVersion             = (& forge --version 2>&1 | Out-String).Trim()
    command                  = "forge test --match-path audit/bughunter-2026-11-06/poc/$Match* -vv"
    exitCode                 = $exit
    implementationCommit     = (& git -C $root rev-parse HEAD).Trim()
    productionSourceFiles    = $before.Count
    productionSourceUnchanged = $unchanged
    compilerSettings         = 'solc 0.8.24, optimizer 500, via_ir, cancun (copied repository profile)'
    pocSha256                = @(Get-ChildItem (Join-Path $PSScriptRoot 'poc\*.sol') | ForEach-Object {
            [pscustomobject]@{ file = $_.Name; sha256 = (Get-FileHash -Algorithm SHA256 $_.FullName).Hash.ToLower() }
        })
} | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 (Join-Path $evidence 'result.json')

Write-Output $raw
Write-Output "EVIDENCE=$evidence EXIT=$exit SOURCE_UNCHANGED=$unchanged"
