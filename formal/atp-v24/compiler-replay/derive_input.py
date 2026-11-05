"""Extract the documented SolcInput from Foundry SolcVersionedInput, without compiling.

Only four explicitly enumerated driver fields are removed. The original raw JSON
lexemes for language, sources and settings are copied verbatim into a new payload.
"""
from __future__ import annotations
import json
from pathlib import Path
import re
from comparison import json_bytes, sha

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REMOVED = {
    "version": "0.8.24",
    "allowPaths": ["C:/Sinera/ATP", "C:/Sinera/ATP/lib"],
    "basePath": "C:/Sinera/ATP",
    "includePaths": ["C:/Sinera/ATP"],
}
RETAINED = {"language", "sources", "settings"}


def need(test, message):
    if not test:
        raise ValueError(message)


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def top_lexemes(raw):
    text = raw.decode("utf-8")
    decoder = json.JSONDecoder(object_pairs_hook=no_duplicates)
    parsed = decoder.decode(text)
    pos = 0
    def whitespace(p):
        while p < len(text) and text[p] in " \t\r\n":
            p += 1
        return p
    pos = whitespace(pos)
    need(text[pos] == "{", "Expected root JSON object")
    pos = whitespace(pos + 1)
    records = {}
    while text[pos] != "}":
        start = pos
        key, pos = decoder.raw_decode(text, pos)
        pos = whitespace(pos)
        need(text[pos] == ":", "Expected root key separator")
        value_start = whitespace(pos + 1)
        value, pos = decoder.raw_decode(text, value_start)
        records[key] = {"entry": text[start:pos].encode(), "value": text[value_start:pos].encode()}
        pos = whitespace(pos)
        if text[pos] == "}":
            break
        need(text[pos] == ",", "Expected root member separator")
        pos = whitespace(pos + 1)
    return parsed, records


def walk(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)


def derive(raw, build):
    envelope, lexemes = top_lexemes(raw)
    need(set(envelope) == RETAINED | set(REMOVED), "Unexpected envelope keys")
    need({key: envelope[key] for key in REMOVED} == REMOVED, "Unexpected driver values")
    need(envelope == build["input"], "Envelope differs from retained build input")
    sources = envelope["sources"]
    need(len(sources) == 67 and set(sources) == set(build["output"]["sources"]), "Expected exact 67-source closure")
    need(all(set(v) == {"content"} for v in sources.values()), "No source URLs/callbacks permitted")
    edges = []
    for path, source in build["output"]["sources"].items():
        need(source["ast"]["absolutePath"] == path, "AST source name mismatch")
        content = sources[path]["content"].encode()
        for node in walk(source["ast"]):
            if node.get("nodeType") != "ImportDirective":
                continue
            target = node["absolutePath"]
            need(target in sources, f"Unembedded import: {path} -> {target}")
            need(node["sourceUnit"] == build["output"]["sources"][target]["ast"]["id"], "Import AST target mismatch")
            start, length, source_id = map(int, node["src"].split(":"))
            snippet = content[start:start + length].decode()
            need(source_id == source["id"] and snippet.startswith("import ") and node["file"] in snippet, "Import/source binding mismatch")
            edges.append({"source": path, "literal": node["file"], "resolved": target, "src": node["src"]})
    payload = b"{\n" + b",\n".join(lexemes[k]["entry"] for k in envelope if k in RETAINED) + b"\n}\n"
    parsed, copied_lexemes = top_lexemes(payload)
    need(parsed == {k: v for k, v in envelope.items() if k in RETAINED}, "JSON value changed")
    fields = []
    for key in RETAINED:
        need(lexemes[key]["value"] == copied_lexemes[key]["value"], f"Raw {key} lexeme changed")
        fields.append({"field": key, "originalRawValueSha256": sha(lexemes[key]["value"]),
                       "derivedRawValueSha256": sha(copied_lexemes[key]["value"]), "rawValueBytesExact": True})
    return payload, {"removedTopLevelFields": REMOVED, "retainedFields": sorted(fields, key=lambda x: x["field"]),
                     "sourceCount": len(sources), "importCount": len(edges), "importClosure": edges,
                     "allImportTargetsEmbedded": True, "sourceUrls": False,
                     "closureLimitation": "Import closure uses the source-bound retained AST; fresh compilation independently checks acceptance. No file-read callback flags are supplied."}


def generate():
    candidate = json.loads((HERE / "candidate.json").read_text())
    original = ROOT / candidate["references"]["compilerInput"]["path"]
    build_path = ROOT / candidate["references"]["staticBuildInfo"]["path"]
    raw, build_raw = original.read_bytes(), build_path.read_bytes()
    need(sha(raw) == candidate["references"]["compilerInput"]["sha256"], "Original input pin mismatch")
    need(sha(build_raw) == candidate["references"]["staticBuildInfo"]["sha256"], "Build-info pin mismatch")
    payload, details = derive(raw, json.loads(build_raw))
    schema = (HERE / "schema-sources" / "StandardCompiler-v0.8.24.cpp").read_text()
    need('keys{"auxiliaryInput", "language", "settings", "sources"}' in schema, "Official root-key schema changed")
    driver = (HERE / "schema-sources" / "foundry-compilers-v0.19.6-solc-mod.rs").read_text()
    need("let solc_output = solc.compile(&input.input)?;" in driver and "pub struct SolcVersionedInput" in driver, "Driver separation anchor missing")
    folder = HERE / "derived-standard-json"
    folder.mkdir(exist_ok=False)
    payload_path = folder / "input.solc-standard-json.json"
    payload_path.write_bytes(payload)
    public_records = [{"path": p.relative_to(ROOT).as_posix(), "sha256": sha(p.read_bytes())} for p in sorted((HERE / "schema-sources").iterdir()) if p.is_file()]
    record = {"schema": "atp-v24-foundry-envelope-extraction-v1", "claim": "DERIVED_STANDARD_JSON_NOT_RAW_ENVELOPE_REPLAY",
              "original": {"path": original.relative_to(ROOT).as_posix(), "sha256": sha(raw)},
              "derived": {"path": payload_path.relative_to(ROOT).as_posix(), "sha256": sha(payload)},
              "extractor": {"path": Path(__file__).relative_to(ROOT).as_posix(), "sha256": sha(Path(__file__).read_bytes())},
              "sourceBuildInfo": {"path": build_path.relative_to(ROOT).as_posix(), "sha256": sha(build_raw)},
              "schemaAndDriverEvidence": public_records, **details,
              "justification": "Foundry SolcVersionedInput flattens compiler version and CliSettings around SolcInput. Its compiler selects version, copies CLI settings, then calls solc.compile(&input.input). Four envelope fields are excluded from stdin; version is separately binary-pinned, filesystem flags omitted because all imports are embedded. Top-level retained value lexemes are copied byte-for-byte.",
              "limitation": "Derived serialization reproduces SolcInput values, not historical stdin whitespace. Installed Forge version maps to inspected published source, not a proved reproducible Forge binary."}
    (folder / "extraction.json").write_bytes(json_bytes(record))
    print(json.dumps({"derived": record["derived"], "extractionSha256": sha((folder / "extraction.json").read_bytes()), "imports": details["importCount"]}, indent=2))


if __name__ == "__main__":
    generate()
