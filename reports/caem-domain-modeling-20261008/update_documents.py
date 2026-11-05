"""Update active local CAEM documentation; keep historical evidence intact."""
from pathlib import Path
import json

DOC=Path('C:/Sinera/SINERA-DOC')
SKILL=DOC/'Skill'
HERE=Path(__file__).resolve().parent
REV='atp-2.4-testnet-20261008'
LINK='../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md'

def write(path,text): path.write_text(text,encoding='utf-8',newline='\n')
def add(path,text):
    old=path.read_text(encoding='utf-8')
    if '## ATP 2.4.0 runtime binding — 2026-10-08' not in old:
        write(path,old.rstrip()+'\n\n'+text.rstrip()+'\n')
def save(path,data): write(path,json.dumps(data,ensure_ascii=False,indent=2)+'\n')

for name in ['caem-atomizer','caem-form-planner']:
    package=SKILL/name
    mpath=package/'manifest.json'
    m=json.loads(mpath.read_text(encoding='utf-8'))
    m.update(atpVersion='2.4.0',documentRevision=REV,releaseState='UNRELEASED_LOCAL_REVISION',runtimeBinding=LINK)
    if name=='caem-form-planner':
        m['runtimeAvailability']='DEPLOYED_BSC_TESTNET'
        m['atpDependencyScope']='UNIMPLEMENTED_DOMAIN_APPLICATION_HANDOFFS_ONLY'
        m['pendingCapabilities']=['CATALOG_PUBLICATION','CAPACITY_RESERVATION','ORDER_ACCEPTANCE','INVOICE_POSTING','REGULATORY_CLEARANCE']
    save(mpath,m)
    path=package/'SKILL.md'
    text=path.read_text(encoding='utf-8').replace('atp: "1.0.0"','atp: "2.4.0"')
    if name=='caem-atomizer' and '  atp:' not in text:
        text=text.replace('  caem-ir: "0.2"','  caem-ir: "0.2"\n  atp: "2.4.0"')
    write(path,text)
    note=f'''## ATP 2.4.0 runtime binding — 2026-10-08

The active local target is ATP **2.4.0**, chain **97**, AtomCore `0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c`. Read the [runtime authority and TimePolicy binding]({LINK}) before producing an ATP mapping. This is local document revision `{REV}`, not a republished upstream package; resolve identity by local path + revision + content hash, not name/version alone.

Skill output remains non-authoritative (`authorityEffect = NONE`). Deployed lifecycle/escrow capabilities do not imply implemented catalog publication, capacity reservation, invoice posting, legal title, or approved commercial facts. `PENDING_ATP` remains appropriate only for a specific unavailable downstream capability; it must not mean that AtomCore itself is undeployed.

`TimePolicy` contains four duration fields in seconds, anchored to actual creation/proposal/activation. It has no calendar/not-before/oracle trigger. Completion may occur immediately after activation; an ACTIVE timeout releases to rootSeller. `ROOT_ONLY` does not disable timeout. If the contract requires proof before payment, use a separately authorized determination/materialization gate or mark the requested escrow semantics unsupported.

Separate action authority (commit, accept, certify, complete, dispute, resolve, submit) and clocks. Preserve rootBuyer as refund beneficiary even when a delegate/executor pays. For cash payouts, rootBuyer is the payer and rootSeller is the intended receiver; an ordinary payout uses protocol RELEASE. Distinguish approved net payable from escrow gross and snapshotted fees. Commercial quantity is not automatically ATP AssetRegistry quantity.
'''
    add(path,note)
    add(package/'README.md',note)

guards={
 '01_product_procurement.md':'Keep ordered, shipped, received, accepted and paid quantities distinct. A carrier/POD is evidence only. Per-lot finality is an application decomposition, not a partial mutation of one finalized Atom.',
 '02_api.md':'Metering and rate limits are external. Materialize bounded usage only after exact usage/value and billing authority are determined. Refund/credit after finality is a new reverse-direction payable.',
 '03_services.md':'Bookings and not-before constraints are external. ROOT_ONLY does not require a certificate and does not stop timeout release. Scope/price amendments require new authorization; pending revision changes only mode and execution/challenge timing.',
 '04_compute.md':'Capacity scheduling, capacity reservation, GPU-hour meters and uptime remain external facts. ATP quantity is registered allocation, not automatic compute metering.',
 '05_construction.md':'Certification, net payable and retention must be separate. A certificate issuer does not automatically gain root/delegate completion rights. Retention/defects calendars cannot be represented as a mandatory certificate check by TimePolicy.',
 '06_insurance.md':'Coverage, loss notice and claim determination remain external. A known approved payout may use a separate payment Atom: insurer as rootBuyer/payer, claimant as rootSeller/receiver. Protocol REFUND returns escrow to the insurer and does not discharge the payout debt.',
 '07_rwa.md':'AssetRegistry allocation is not legal title, custody, eligibility or external registry settlement. Coupon/redemption cash direction is issuer payer=rootBuyer, recipient=rootSeller. Multi-leg DvP and arbitrary SettlementGroup atomicity are not native runtime guarantees.',
 '08_subscription_saas.md':'Unroll authorized finite periods; no automatic recurring debit or calendar renewal is implied. Delegation periodSeconds is a budget period anchored to its session, not a subscription calendar. Cancellation affects future materialization, not finalized history.',
 '09_msa_sow.md':'MSA establishes candidate policy/authority context; exact SOW milestones are separate bounded units. Graph REQUIRES/MATERIALIZES_AFTER is checked by the application, not by AtomCore.',
 '10_framework_calloff.md':'Framework validity, aggregate caps and award authority remain explicit gates. Per-session budgets do not create a universal cap across roots or multiple sessions. Only a specifically authorized call-off becomes an exact candidate.',
 '11_lease_rental.md':'Rent and approved deposit return are distinct payables. Generic ACTIVE timeout RELEASE is not a faithful default-refund security deposit. Deposit refund: landlord payer=rootBuyer, tenant receiver=rootSeller; protocol RELEASE pays the tenant. Inspection/damages need separate authority.',
 '12_employment_confidentiality.md':'Approved finite payroll/reimbursement can be payment units, subject to exact net/gross and recipient authority. Employment classification, statutory timing and indefinite NDA/confidentiality duties remain external legal/policy constraints, not finalized escrow Atoms.'
}
for filename,guard in guards.items():
    add(SKILL/'caem-atomizer/references'/filename,f'''## ATP 2.4.0 runtime binding — 2026-10-08

{guard}

Apply the [current runtime mapping](../../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md). Candidate authority stays `NONE`; exact TimePolicy and fees require separately approved terms. Deployed testnet authority addresses share one controller, so operational separation is not established by address separation alone.
''')

shared=DOC/'caem-commercial-shared'
mpath=shared/'manifest.json'
m=json.loads(mpath.read_text(encoding='utf-8'))
m.update(atpVersion='2.4.0',documentRevision=REV,releaseState='UNRELEASED_LOCAL_REVISION',runtimeBinding='runtime/ATP_2_4_RUNTIME_BINDING.md')
save(mpath,m)
path=shared/'README.md'
write(path,path.read_text(encoding='utf-8').replace('ATP: 1.0.0','ATP runtime target: 2.4.0'))
add(path,f'''## ATP 2.4.0 runtime binding — 2026-10-08

Read [ATP_2_4_RUNTIME_BINDING.md](runtime/ATP_2_4_RUNTIME_BINDING.md) for the deployed chain-97 snapshot, action-specific authority, exact time boundaries, fee/net-payable mapping and unsupported semantics. This shared package still grants no business or protocol authority.

Local document revision: `{REV}`; release state: `UNRELEASED_LOCAL_REVISION`. Existing package semantic versions identify their upstream lineage, not byte-identical published artifacts. Use local path, document revision and SHA256SUMS together. The historical duplicate supply-risk root remains unresolved; a local content snapshot does not designate a canonical remote root.

The 2026-08-14 conformance baseline and old research documents are historical. The current local runtime binding is additional evidence, not a rewrite of that baseline or a blanket production-readiness claim.
''')

cross=SKILL/'caem-cross-skill-conformance'
mpath=cross/'manifest.json'
m=json.loads(mpath.read_text(encoding='utf-8'))
m.update(atpVersion='2.4.0',documentRevision=REV,releaseState='UNRELEASED_LOCAL_REVISION',runtimeBinding=LINK,
         currentReport='reports/local-atp-2.4-report.json',historicalBaseline='reports/baseline-report.json')
save(mpath,m)
note=f'''## ATP 2.4.0 runtime binding — 2026-10-08

The active local documentation target is ATP **2.4.0**. See [runtime binding]({LINK}) and [current local conformance report](reports/local-atp-2.4-report.json). The suite remains static and `runtimeVerified = false` means **not verified by this static suite**; separately pinned deployed-runtime evidence is referenced by the current report.

`reports/baseline-report.json`, `registry/package-registry.json` and the canonicalization proposal/diff preserve the historical **2026-08-14 / ATP 1.0.0** baseline. Their old missing-atomizer-pin warning describes that snapshot. The current local atomizer manifest now explicitly pins ATP 2.4.0. The remote supply-risk canonical-root decision remains unresolved; local path/content hashes do not resolve it.

Package versions retain upstream lineage; document revision `{REV}` and current hashes distinguish these unreleased local edits from the published artifacts. No skill gains action authority from the runtime update.
'''
add(cross/'README.md',note)
add(cross/'CONFORMANCE.md',note)
ref=cross/'references/03_source_of_truth_uniqueness.md'
text=ref.read_text(encoding='utf-8').replace('## Current blocker','## Historical baseline blocker (remote canonical root still unresolved)').replace('## Version-pin warning','## Historical version-pin warning (2026-08-14 snapshot)').replace('but the current manifest does not contain','but that historical manifest did not contain')
write(ref,text)
add(ref,'''## ATP 2.4.0 runtime binding — 2026-10-08

The current local atomizer manifest now contains `atpVersion = 2.4.0`. This closes the missing-pin warning only for this local document revision. It does not retroactively change the old baseline. The local identity tuple additionally includes `documentRevision` and a content hash; a local file path does not select either unresolved remote supply-risk root.
''')
add(cross/'references/04_runtime_boundary.md','''## ATP 2.4.0 runtime binding — 2026-10-08

An external deployed snapshot is now pinned by the [current runtime binding](../../../caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md). Its receipt, bytecode and read-only probe evidence has its own scope. Static fixture success still cannot prove runtime behavior, legal truth or independent control of authority keys. Read current and historical reports separately.
''')
# One schema accepts both explicitly versioned report generations; runtimeVerified stays false.
schema_path=cross/'assets/schemas/conformance-report.schema.json'
schema=json.loads(schema_path.read_text(encoding='utf-8'))
schema['properties']['atpVersion']={'enum':['1.0.0','2.4.0']}
save(schema_path,schema)

current={
 'reportId':'local-docs-atp-2.4-20261008','generatedAt':'2026-10-08',
 'suiteVersion':'0.1.0','caemIrVersion':'0.2','atpVersion':'2.4.0','status':'BLOCKED',
 'runtimeVerified':False,'packageIdentityStatus':'BLOCKED','fixtureStatus':'PASS',
 'counts':{'fixtures':36,'fixturePasses':36,'blockers':1,'warnings':2,'packageNames':15,'packageRoots':15},
 'blockers':[{'code':'UPSTREAM_CANONICAL_ROOT_UNRESOLVED','package':'caem-supply-risk-analytics@0.1.0',
              'message':'The user-supplied local path is pinned for this analysis; neither of the two remote canonical roots is selected.'}],
 'warnings':[{'code':'UNRELEASED_LOCAL_DOCUMENT_REVISION','message':'Package versions retain upstream lineage; documentRevision and SHA256 distinguish edited local artifacts.'},
             {'code':'AUTHORITY_CONTROLLER_SEPARATION_NOT_ACHIEVED','message':'Three authority wallets and three award seats are controlled by the same seller/admin owner on this testnet.'}],
 'assertions':[{'id':'STATIC_FIXTURES','status':'PASS','detail':'36 declared authority fixtures checked by the static suite; this is not runtime execution.'},
               {'id':'ATOMIZER_ATP_PIN','status':'PASS','detail':'Current local manifest explicitly pins ATP 2.4.0.'},
               {'id':'EXTERNAL_RUNTIME_EVIDENCE','status':'SEPARATELY_SCOPED','detail':str(HERE/'testnet-readonly-results.json')},
               {'id':'LOCAL_PATH_SCOPE','status':'PINNED_NOT_CANONICAL','detail':'15 local package directories including shared and conformance; current hashes recorded separately.'}],
 'authorityEffect':'NONE'
}
save(cross/'reports/local-atp-2.4-report.json',current)
print('Updated shared, atomizer, form planner, conformance and 12 domain references; historical report and registry bytes retained.')
