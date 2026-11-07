#!/usr/bin/env python3
from pathlib import Path
import json, sys
try:
    import jsonschema
    from referencing import Registry, Resource
except ImportError:
    print("Requires jsonschema and referencing: pip install jsonschema referencing", file=sys.stderr)
    sys.exit(2)
ROOT=Path(__file__).resolve().parents[1]
SCHEMAS=ROOT/'assets'/'schemas'
if len(sys.argv)!=2:
    print("usage: validate_caem_ir.py <caem-ir.json>", file=sys.stderr); sys.exit(2)
main=json.loads((SCHEMAS/'caem-ir.schema.json').read_text())
registry=Registry()
for p in SCHEMAS.glob('*.schema.json'):
    obj=json.loads(p.read_text())
    registry=registry.with_resource(obj['$id'], Resource.from_contents(obj))
instance=json.loads(Path(sys.argv[1]).read_text())
validator=jsonschema.Draft202012Validator(main, registry=registry)
errors=sorted(validator.iter_errors(instance), key=lambda e:list(e.path))
if errors:
    for e in errors: print(f"{'/'.join(map(str,e.path)) or '<root>'}: {e.message}")
    sys.exit(1)
print("PASS")
