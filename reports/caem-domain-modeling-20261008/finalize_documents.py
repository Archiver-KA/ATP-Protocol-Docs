"""Finalize local document checksums and a reviewable before/after change record."""
from pathlib import Path
import difflib
import hashlib
import json
import zipfile

HERE=Path(__file__).resolve().parent
DOC=Path('C:/Sinera/SINERA-DOC')
REV='atp-2.4-testnet-20261008'
roots=sorted((DOC/'Skill').iterdir())+[DOC/'caem-commercial-shared']
roots=[p for p in roots if (p/'manifest.json').is_file()]
assert len(roots)==15
def sha(data): return hashlib.sha256(data).hexdigest()
def save(name,data): (HERE/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
package_results=[]
for root in roots:
    manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    assert manifest['atpVersion']=='2.4.0',root
    assert manifest['documentRevision']==REV,root
    assert manifest['releaseState']=='UNRELEASED_LOCAL_REVISION',root
    binding=(root/manifest['runtimeBinding']).resolve()
    assert binding.is_file(),(root,binding)
    files=[p for p in sorted(root.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt' and '__pycache__' not in p.parts]
    checksums=[f'{sha(p.read_bytes())}  {p.relative_to(root).as_posix()}' for p in files]
    (root/'SHA256SUMS.txt').write_text('\n'.join(checksums)+'\n',encoding='utf-8')
    for line in checksums:
        expected,rel=line.split('  ',1)
        assert sha((root/rel).read_bytes())==expected
    package_results.append({'name':manifest['name'],'upstreamVersion':manifest['version'],
                            'root':str(root),'documentRevision':REV,'atpVersion':'2.4.0',
                            'fileCount':len(files),'checksumManifestSHA256':sha((root/'SHA256SUMS.txt').read_bytes()),
                            'checksumsVerified':True})

original=json.loads((HERE/'source-inventory.json').read_text(encoding='utf-8'))
before={Path(x['path']).relative_to(DOC).as_posix():x for x in original['files']}
current={p.relative_to(DOC).as_posix():p for root in roots for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
changes=[]
diff=[]
with zipfile.ZipFile(HERE/'source-before-update.zip') as archive:
    for rel,path in sorted(current.items()):
        data=path.read_bytes()
        old=before.get(rel)
        if old and old['sha256']==sha(data): continue
        oldbytes=archive.read(rel) if old else b''
        changes.append({'path':str(path),'kind':'MODIFIED' if old else 'ADDED',
                        'beforeSHA256':old['sha256'] if old else None,'afterSHA256':sha(data)})
        try:
            diff.extend(difflib.unified_diff(oldbytes.decode('utf-8').splitlines(keepends=True),
                                           data.decode('utf-8').splitlines(keepends=True),
                                           fromfile='before/'+rel,tofile='after/'+rel))
        except UnicodeDecodeError: pass
    removed=sorted(set(before)-set(current))
    assert not removed,removed
    preserved=[]
    for rel in ['Skill/caem-cross-skill-conformance/reports/baseline-report.json',
                'Skill/caem-cross-skill-conformance/registry/package-registry.json',
                'Skill/caem-cross-skill-conformance/registry/supply-risk-canonicalization-diff.json',
                'Skill/caem-cross-skill-conformance/reports/supply-risk-canonicalization-proposal-v0.1.md']:
        assert archive.read(rel)==(DOC/rel).read_bytes(),rel
        preserved.append(rel)
(HERE/'documentation-changes.diff').write_text(''.join(diff),encoding='utf-8')
save('documentation-update.json',{'status':'LOCAL_DOCUMENT_REVISION_COMPLETE','documentRevision':REV,
     'upstreamPublished':False,'contractsChanged':False,'onchainChanges':False,
     'backup':str(HERE/'source-before-update.zip'),'originalFileCount':len(before),
     'currentFileCount':len(current),'changedFileCount':len(changes),
     'packageCount':len(package_results),'packages':package_results,'changes':changes,
     'historicalArtifactsPreservedByteForByte':preserved,
     'sourceInventoryBeforeSHA256':sha((HERE/'source-inventory.json').read_bytes()),
     'backupSHA256':sha((HERE/'source-before-update.zip').read_bytes())})
save('source-current-inventory.json',{'scope':'FINAL_LOCAL_DOCUMENT_SNAPSHOT_NOT_REMOTE_CANONICAL_IDENTITY',
                                    'files':[{'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in current.values()]})
print(json.dumps({'packages':len(package_results),'changedFiles':len(changes),'currentFiles':len(current),
                  'originalFiles':len(before),'checksumPasses':len(package_results),'historicalPreserved':len(preserved)}))
