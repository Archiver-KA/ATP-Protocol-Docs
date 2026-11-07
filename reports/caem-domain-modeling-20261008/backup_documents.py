from pathlib import Path
import json, hashlib, zipfile

HERE=Path(__file__).resolve().parent
DOC=Path('C:/Sinera/SINERA-DOC')
inventory=json.loads((HERE/'source-inventory.json').read_text(encoding='utf-8'))
archive=HERE/'source-before-update.zip'
if archive.exists():
    raise SystemExit('Backup already exists; not overwriting')
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED) as z:
    for item in inventory['files']:
        path=Path(item['path'])
        data=path.read_bytes()
        assert hashlib.sha256(data).hexdigest()==item['sha256'],str(path)
        z.writestr(path.relative_to(DOC).as_posix(),data)
print(f'Preserved {len(inventory["files"])} original files in {archive}')
