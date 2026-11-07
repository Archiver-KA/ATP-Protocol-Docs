"""Strict compiler-field comparison. No CBOR, metadata or immutable normalization."""
from __future__ import annotations

import hashlib
import json
import re

MISSING_FIELD = {"$atpCompilerReplayFieldAbsent": True}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def object_bytes(value: str) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Bytecode object must be a string")
    # Foundry uses the 0x transport marker; standard JSON does not. No code bytes
    # or metadata trailer are removed. Unlinked placeholders fail closed.
    text = value[2:] if value.startswith("0x") else value
    if len(text) % 2 or not re.fullmatch(r"[0-9a-fA-F]*", text):
        raise ValueError("Bytecode is not complete even-length hex; unresolved library placeholders are unsupported")
    return bytes.fromhex(text)


def cbor_diagnostic(raw: bytes) -> dict:
    if len(raw) < 2:
        return {"trailerLength": None, "trailerSha256": None}
    length = int.from_bytes(raw[-2:], "big")
    if length + 2 > len(raw):
        return {"trailerLength": length, "trailerSha256": None}
    return {"trailerLength": length, "trailerSha256": sha(raw[-length - 2:]),
            "scope": "Length-delimited trailer diagnostic only; no decoding or stripping is used in comparisons."}


def compiler_fields(contract: dict) -> dict:
    evm = contract["evm"]
    creation, runtime = evm["bytecode"], evm["deployedBytecode"]
    return {"creation": object_bytes(creation["object"]), "runtime": object_bytes(runtime["object"]),
            "rawMetadata": contract["metadata"], "abi": contract["abi"],
            "immutableReferences": runtime.get("immutableReferences", MISSING_FIELD), "methodIdentifiers": evm["methodIdentifiers"],
            "creationLinkReferences": creation["linkReferences"], "runtimeLinkReferences": runtime["linkReferences"],
            "creationSourceMap": creation["sourceMap"], "runtimeSourceMap": runtime["sourceMap"]}


def production_fields(artifact: dict) -> dict:
    creation, runtime = artifact["bytecode"], artifact["deployedBytecode"]
    return {"creation": object_bytes(creation["object"]), "runtime": object_bytes(runtime["object"]),
            "rawMetadata": artifact["rawMetadata"], "abi": artifact["abi"],
            "immutableReferences": runtime.get("immutableReferences", MISSING_FIELD), "methodIdentifiers": artifact["methodIdentifiers"],
            "creationLinkReferences": creation["linkReferences"], "runtimeLinkReferences": runtime["linkReferences"],
            "creationSourceMap": creation["sourceMap"], "runtimeSourceMap": runtime["sourceMap"]}


def value_record(value) -> dict:
    if isinstance(value, bytes):
        return {"representation": "complete-bytecode-bytes", "bytes": len(value), "sha256": sha(value), **cbor_diagnostic(value)}
    if isinstance(value, str):
        return {"representation": "exact-utf8-string", "bytes": len(value.encode("utf-8")), "sha256": sha(value.encode("utf-8"))}
    return {"representation": "exact-json-tree", "sha256": sha(json_bytes(value))}


def compare_fields(actual: dict, expected: dict) -> dict:
    if set(actual) != set(expected):
        raise ValueError("Compared field sets differ")
    fields = {}
    for name in sorted(expected):
        left, right = actual[name], expected[name]
        record = {"equal": left == right, "replayed": value_record(left), "reference": value_record(right)}
        if left != right and isinstance(left, bytes) and isinstance(right, bytes):
            record["firstDifferentByte"] = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b), min(len(left), len(right)))
        fields[name] = record
    return {"allExact": all(x["equal"] for x in fields.values()), "fields": fields}


def compare_module(replayed: dict, static: dict, production: dict) -> dict:
    actual = compiler_fields(replayed)
    against_static = compare_fields(actual, compiler_fields(static))
    against_production = compare_fields(actual, production_fields(production))
    return {"allExact": against_static["allExact"] and against_production["allExact"],
            "retainedStatic": against_static, "mappedProduction": against_production}
