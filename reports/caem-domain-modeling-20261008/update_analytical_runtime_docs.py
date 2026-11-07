"""Apply authorized local documentation revision to the eleven analytical packages."""
from pathlib import Path
import hashlib
import json
import re

ROOT=Path('C:/Sinera/SINERA-DOC/Skill')
HERE=Path(__file__).resolve().parent
NAMES=['caem-market-intelligence','caem-counterparty-research','caem-sourcing-strategy','caem-negotiation-planner','caem-commercial-offer-analyzer','caem-procurement-optimizer','caem-logistics-observer','caem-supply-risk-analytics','caem-b2b-engagement','caem-sales-planning','caem-dispute-assurance']
BINDING='../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md'
NOTE=(
 '## Current runtime binding — local document revision\n\n'
 'This unreleased local revision `atp-2.4-testnet-20261008` targets **ATP 2.4.0 deployed on BSC Testnet (chain 97)**. '
 f'Use the [runtime binding]({BINDING}) for the deployment identity, contract roles, authority separation and TimePolicy limits. '
 'This Skill still has `authorityEffect = NONE`; deployment does not authorize analysis, drafts, observations or evidence to become commercial decisions or transactions. '
 'Business capabilities not provided by the deployed contracts or an independently authorized integration remain `PENDING_ATP`; this marker does not mean that the ATP core is undeployed.\n\n'
 'Package version and upstream dependency labels are retained for provenance. **Release state: `UNRELEASED_LOCAL_REVISION`.** '
 'The document revision and file hashes distinguish these local bytes from the published/upstream package; the unchanged version is not a claim of identical content or a new published release. '
 'Historical research and conformance results retain their original scope. This revision does not resolve or canonicalize the duplicate upstream supply-risk package identity.\n\n'
)
changes=[]

def save(path,text):
    old=path.read_bytes()
    new=text.encode('utf-8')
    if old==new:return
    path.write_bytes(new)
    changes.append({'path':str(path),'beforeSHA256':hashlib.sha256(old).hexdigest(),'afterSHA256':hashlib.sha256(new).hexdigest()})

def replace(path,pairs):
    text=path.read_text(encoding='utf-8')
    for old,new in pairs:
        if old not in text:raise RuntimeError(f'Missing exact source in {path}: {old}')
        text=text.replace(old,new)
    save(path,text)

for name in NAMES:
    base=ROOT/name
    for filename in ('README.md','SKILL.md'):
        path=base/filename
        text=path.read_text(encoding='utf-8')
        if '## Current runtime binding — local document revision' in text:raise RuntimeError('Already updated '+str(path))
        text=text.replace('atp: "1.0.0"','atp: "2.4.0"').replace('ATP 1.0.0','ATP 2.4.0').replace('ATP: 1.0.0','ATP: 2.4.0').replace('ATP: `1.0.0`','ATP: `2.4.0`').replace('ATP interface target: `1.0.0`','ATP interface target: `2.4.0`')
        title=re.search(r'^# [^\n]+\n',text,re.M)
        if not title:raise RuntimeError('No title '+str(path))
        text=text[:title.end()]+'\n'+NOTE+text[title.end():].lstrip('\n')
        save(path,text)
    path=base/'manifest.json'
    doc=json.loads(path.read_text(encoding='utf-8'))
    assert doc['atpVersion']=='1.0.0'
    doc.update(atpVersion='2.4.0',documentRevision='atp-2.4-testnet-20261008',releaseState='UNRELEASED_LOCAL_REVISION',runtimeBinding=BINDING)
    if name=='caem-sales-planning':
        doc['atpDependencyScope']='ORDER_PROMISING_RESERVATION_SALES_ORDER_BUSINESS_INTEGRATIONS'
        doc['atpRuntimeState']='DEPLOYED_BSC_TESTNET'
    save(path,json.dumps(doc,ensure_ascii=False,indent=2)+'\n')

replace(ROOT/'caem-counterparty-research'/'SKILL.md',[
 ('AssetRegistry, ResolutionManager, or SettlementEngine','AssetRegistry, ArbitrationCaseManager, ArbitrationAwardAuthority, or SettlementEngine')])

base=ROOT/'caem-dispute-assurance'
replace(base/'README.md',[
 ('ATP -> execution truth\nResolutionManager -> authorized decision truth','AtomCore -> lifecycle validation and finalization\nArbitrationCaseManager -> dispute case state and authorized decision validation/consumption\nArbitrationAwardAuthority -> ERC-1271 verification of the configured award committee proof\nSettlementEngine -> settlement effects authorized by AtomCore'),
 ('-> authorized resolver\n-> ResolutionManager\n-> AtomCore\n-> SettlementEngine','-> authorized root consensus / designated arbitration process\n-> AtomCore entrypoint and ArbitrationCaseManager checks\n   (award proof verified by ArbitrationAwardAuthority)\n-> AtomCore finalization\n-> SettlementEngine')])
replace(base/'SKILL.md',[
 ('- become `ResolutionManager`;','- become `ArbitrationCaseManager`, `ArbitrationAwardAuthority`, a root principal, or another designated decision authority;'),
 ('Authorized resolver / ResolutionManager\n        ↓\nAtomCore validation','Authorized root consensus / designated arbitration process\n        ↓\nAtomCore entrypoint and ArbitrationCaseManager checks\n(ArbitrationAwardAuthority verifies award proof when applicable)\n        ↓\nAtomCore validation and finalization'),
 ('ResolutionManager\n= authorized dispute-resolution decision truth','ArbitrationCaseManager\n= dispute case state, snapshotted authority and decision validation/consumption\n\nArbitrationAwardAuthority\n= ERC-1271 verification of the configured award committee proof; no lifecycle or settlement authority\n\nSettlementEngine\n= settlement effects authorized by AtomCore'),
 ('the authoritative `ResolutionManager` decision','a valid consensus or award consumed by `ArbitrationCaseManager`'),
 ('PENDING\nACTIVE\nDISPUTED\nFINALIZED\nCANCELLED','PENDING_ACCEPTANCE\nPENDING_REACCEPTANCE\nACTIVE\nDISPUTED\nFINALIZED'),
 ('This Skill MUST NOT create a competing lifecycle for the atom.','`CANCELLED` and `EXPIRED` are terminal outcomes of a `FINALIZED` Atom, not additional lifecycle states.\n\nThis Skill MUST NOT create a competing lifecycle for the atom.'),
 ('root / authorized party opens dispute','rootBuyer or rootSeller opens an enabled dispute within the on-chain opening window'),
 ('authorized resolver\n        ↓\nResolutionManager decision\n        ↓\nAtomCore verifies dispute-valid state','authorized root consensus / designated arbitration process\n        ↓\nAtomCore entrypoint asks ArbitrationCaseManager to validate and consume the decision\n(award committee proof is verified by ArbitrationAwardAuthority)\n        ↓\nAtomCore verifies dispute-valid state'),
 ('`resolution recommendation -> ResolutionManager decision`','`resolution recommendation -> valid consensus or arbitration award`')])
replace(base/'references'/'01_atp_caem_boundaries.md',[
 ('Sinera current normative architecture and `caem-atomizer`.','ATP 2.4.0 deployed/code-derived architecture, `caem-atomizer`, and the [current runtime binding](../../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md).'),
 ('ResolutionManager = dispute-resolution decision truth','ArbitrationCaseManager = dispute case state and decision validation/consumption\nArbitrationAwardAuthority = ERC-1271 verification of configured award committee proof\nSettlementEngine = settlement effects authorized by AtomCore'),
 ('- ResolutionManager is decision-only.','- ArbitrationCaseManager validates and consumes authorized consensus/award decisions; ArbitrationAwardAuthority verifies committee proofs. Neither writes AtomCore lifecycle state or directly executes settlement.\n- A Skill finding does not grant root, approval, execution, case-attestation, or award authority. Each role remains distinct and must satisfy the deployed route and time checks.'),
 ('-> authorized resolver\n-> ResolutionManager decision\n-> AtomCore\n-> SettlementEngine','-> authorized root consensus / designated arbitration process\n-> AtomCore entrypoint and ArbitrationCaseManager decision checks\n   (ArbitrationAwardAuthority verifies award committee proof)\n-> AtomCore finalization\n-> SettlementEngine')])
replace(base/'references'/'09_counterparty_authorization_verification.md',[
 ('Verification supports a resolver/application decision. It does not mutate AtomCore, EscrowVault, AssetRegistry, or ResolutionManager state.','Verification supports an authorized party/application decision. It grants no root, approval, execution, case-attestation or award authority and does not mutate AtomCore, EscrowVault, AssetRegistry, ArbitrationCaseManager, ArbitrationAwardAuthority or SettlementEngine state. See the [ATP 2.4.0 runtime binding](../../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md); the applicable consensus signatures or award proof and on-chain deadlines still require independent validation.')])
path=base/'COMMERCIAL_ASSURANCE_RESEARCH_DISTILLATION_v0.1.md'
text=path.read_text(encoding='utf-8')
banner='> Historical research snapshot: the following text preserves the original pre-2.4 architecture terminology, including `ResolutionManager`; it is not the current deployed module map. For this unreleased local document revision, use the [ATP 2.4.0 runtime binding](../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md) and active SKILL/reference notes. Historical statements below have not been rewritten.\n\n'
save(path,banner+text)

base=ROOT/'caem-sales-planning'
replace(base/'README.md',[
 ('ATP/order-promising/reservation nodes not yet implemented in Sinera are represented as `PENDING_ATP`.','ATP 2.4.0 core is deployed on BSC Testnet. Order-promising, business inventory reservation and sales-order integrations not implemented by that core or a separately verified authorized integration are represented as `PENDING_ATP`.')])
replace(base/'SKILL.md',[
 ('ATP-dependent execution nodes when implemented','ATP 2.4.0 core through independently authorized, supported actions; future business integrations remain PENDING_ATP'),
 ('ATP-dependent nodes that are not yet implemented remain explicitly:','The deployed ATP 2.4.0 core is available. Order-promising, business inventory reservation and sales-order integrations not provided by the core or a separately verified authorized integration remain explicitly:'),
 ('Until the relevant ATP/order-promising node exists in Sinera,','Until the relevant order-promising/business reservation integration exists in Sinera (the deployed ATP 2.4.0 core alone does not establish this capability),'),
 ('ATP-dependent promise / reservation / sales-order execution nodes\n        = PENDING_ATP until implemented.','Future business promise / inventory reservation / sales-order integrations\n        = PENDING_ATP until independently implemented and authorized.\nATP 2.4.0 core on BSC Testnet\n        = deployed; does not turn candidate planning supply into real-world inventory truth.')])
replace(base/'references'/'04_cross_skill_flow_and_authority.md',[
 ('ATP-dependent promise, reservation and sales-order execution nodes are `PENDING_ATP` until implemented.','ATP 2.4.0 core is deployed on BSC Testnet; see the [runtime binding](../../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md). Business order-promising, real-world inventory reservation and sales-order integrations remain `PENDING_ATP` until independently implemented and authorized. On-chain Atom/asset state does not establish ERP availability or a real-world sales promise.')])
path=base/'references'/'02_supply_promise_and_allocation_boundary.md'
text=path.read_text(encoding='utf-8')
banner='> Historical research adaptation (2026-08-16): the original implementation-readiness sentence below is retained as provenance. Current scope: ATP 2.4.0 core is deployed on BSC Testnet; `PENDING_ATP` applies to missing order-promising/business inventory reservation integrations, not to core deployment. See the [current runtime binding](../../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md).\n\n'
save(path,banner+text)

path=HERE/'domains-01-06.md'
text=path.read_text(encoding='utf-8')
text=text.replace('README shared còn ghi ATP 1.0.0; khi khác runtime 2.4.0, áp dụng thứ tự source-of-truth của Atomizer, không dùng số phiên bản shared để suy ra ABI/runtime.','Snapshot ban đầu của README shared ghi ATP 1.0.0; bản tài liệu local `atp-2.4-testnet-20261008` hiện đã pin ATP 2.4.0. Vẫn áp dụng thứ tự source-of-truth của Atomizer, không dùng nhãn phiên bản tài liệu để tự suy ra ABI/runtime hoặc quyền thực thi.')
text=re.sub(r'(C:/Sinera/SINERA-DOC/Skill/caem-atomizer/SKILL\.md:)(\d+)',lambda m:m.group(1)+str(int(m.group(2))+1 if int(m.group(2))>=7 else int(m.group(2))),text)
save(path,text)

(HERE/'analytical-doc-changes.json').write_text(json.dumps({'documentRevision':'atp-2.4-testnet-20261008','scope':NAMES,'changeOperations':changes,'notes':['Package versions and historical researchSources retained.','No schema or validator changed by this script.','Supply-risk duplicate identity remains unresolved.','Source package checksums to be regenerated centrally after all edits.']},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'changedFiles':len(set(c['path'] for c in changes)),'changeOperations':len(changes),'report':str(HERE/'analytical-doc-changes.json')},ensure_ascii=False))
