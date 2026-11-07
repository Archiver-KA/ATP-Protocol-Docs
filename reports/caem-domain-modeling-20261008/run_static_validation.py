"""Run reviewed local read-only validators, retaining historical baseline meaning."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
import subprocess
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
DOC = Path('C:/Sinera/SINERA-DOC')
DEPS = Path('C:/Users/proje/AppData/Local/Programs/Python/Python312/Lib/site-packages')
sys.path.append(str(DEPS))
WRAPPER = "import sys,runpy; sys.path.append(sys.argv[1]); script=sys.argv[2]; sys.argv=sys.argv[2:]; runpy.run_path(script,run_name='__main__')"
CONFIG = [
 ('caem-atomizer', 'validate_fixture_set.py', 'JSON Schema validation of fixture descriptions and IDs/count; not execution of their input/expected behavior'),
 ('caem-b2b-engagement','validate_engagement.py','Schema metaschema checks; fixture count/IDs; static authority and prohibited-action constants'),
 ('caem-commercial-offer-analyzer','validate_offer_analysis.py','Schema metaschema checks; fixture count/IDs; static authority and prohibited-action constants'),
 ('caem-counterparty-research','validate_counterparty.py','JSON parsing, fixture shape/count/IDs, manifest counts and SKILL invariant text'),
 ('caem-cross-skill-conformance','validate_conformance.py','JSON Schema validation of 36 described flows and historical report; baseline BLOCKED invariants, not runtime or behavioral execution'),
 ('caem-dispute-assurance','validate_fixture_set.py','Fixture JSON parsing, shape/count/IDs only; defined FORBIDDEN_KEYS are not checked by this entrypoint'),
 ('caem-form-planner','validate_form_planner.py','Schema JSON titles, references, domain enum, authority constants and fixture IDs/labels; not full schema validation'),
 ('caem-logistics-observer','validate_logistics.py','Schema metaschema checks; fixture count/IDs/labels; static authority constants'),
 ('caem-market-intelligence','validate_market.py','JSON parsing of schemas and fixture descriptions only'),
 ('caem-negotiation-planner','validate_negotiation.py','JSON parsing, fixture count/IDs/expected shape, static authority constants'),
 ('caem-procurement-optimizer','validate_procurement.py','Schema JSON titles, static authority constants and fixture IDs/labels'),
 ('caem-sales-planning','validate_sales_planning.py','Fixture count and authorityEffectExpected only; output-package branch not exercised'),
 ('caem-sourcing-strategy','validate_sourcing.py','JSON parsing, fixture count/IDs/authority/expected presence'),
 ('caem-supply-risk-analytics','validate_supply_risk.py','JSON parsing, fixture count/IDs and static authority constants'),
 ('caem-commercial-shared','validate_shared.py','JSON parsing of shared schemas and fixture descriptions only'),
]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(root):
    return {str(p):sha(p) for sub in (root/'Skill',root/'caem-commercial-shared') for p in sub.rglob('*') if p.is_file() and p.suffix in {'.json','.jsonl','.md','.py'}}

def run_one(spec):
    name,script,scope,base,args = spec
    path = base/'scripts'/script
    command = [sys.executable,'-X','utf8','-B','-c',WRAPPER,str(DEPS),str(path),*map(str,args)]
    started=time.monotonic()
    result=subprocess.run(command,cwd=base,capture_output=True,text=True,encoding='utf-8',timeout=120)
    return {'package':name,'validator':str(path),'validatorSHA256':sha(path),'command':command,'cwd':str(base),'exitCode':result.returncode,'status':'STATIC_CHECKS_PASS' if result.returncode==0 else 'STATIC_CHECKS_FAIL','elapsedSeconds':round(time.monotonic()-started,3),'stdout':result.stdout.strip(),'stderr':result.stderr.strip(),'scope':scope,'behavioralExecution':False,'runtimeExecution':False}

def main():
    phase=sys.argv[1] if len(sys.argv)>1 else 'before'
    if phase not in {'before','after'}:
        raise SystemExit('usage: run_static_validation.py before|after')
    root=DOC
    if phase=='before':
        root=HERE/'baseline-source'
        root.mkdir(exist_ok=True)
        with zipfile.ZipFile(HERE/'source-before-update.zip') as archive:
            for member in archive.infolist():
                dest=(root/member.filename).resolve()
                if not dest.is_relative_to(root.resolve()):
                    raise RuntimeError('Archive path outside baseline directory')
                if member.is_dir():
                    dest.mkdir(parents=True,exist_ok=True)
                else:
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    data=archive.read(member)
                    if dest.exists() and dest.read_bytes()!=data:
                        raise RuntimeError('Existing baseline differs: '+str(dest))
                    if not dest.exists():
                        dest.write_bytes(data)
    before=inventory(root)
    specs=[]
    for name,script,scope in CONFIG:
        base=root/name if name=='caem-commercial-shared' else root/'Skill'/name
        if phase=='after' and name=='caem-cross-skill-conformance':
            scope+='; current local ATP 2.4 report, manifest revision and binding-file presence checked separately while historical baseline remains unchanged'
        args=[base/'evals'/'fixtures.jsonl'] if name=='caem-sales-planning' else []
        specs.append((name,script,scope,base,args))
    with ThreadPoolExecutor(max_workers=4) as executor:
        results=list(executor.map(run_one,specs))
    models=[]
    for path in sorted((HERE/'models').glob('*.json')):
        model_before=sha(path)
        result=run_one(('caem-atomizer','validate_caem_ir.py','Draft 2020-12 validation of supplied CAEM IR JSON against registered local schemas; not behavioral/authority/runtime validation',root/'Skill'/'caem-atomizer',[path]))
        result.update(model=str(path),modelSHA256Before=model_before,modelSHA256After=sha(path))
        result['modelUnchangedDuringValidation']=result['modelSHA256Before']==result['modelSHA256After']
        models.append(result)
    after=inventory(root)
    changed=sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p))
    historical=root/'Skill'/'caem-cross-skill-conformance'/'reports'/'baseline-report.json'
    baseline=json.loads(historical.read_text(encoding='utf-8'))
    current_path=root/'Skill'/'caem-cross-skill-conformance'/'reports'/'local-atp-2.4-report.json'
    current_conformance=({'path':str(current_path),'sha256':sha(current_path),**json.loads(current_path.read_text(encoding='utf-8'))} if current_path.exists() else None)
    failures=sum(r['exitCode']!=0 for r in results+models)
    stable=not changed and all(r['modelUnchangedDuringValidation'] for r in models)
    report={
      'schemaVersion':1,'reviewedAtUTC':datetime.now(timezone.utc).isoformat(),'requestedReportDate':'2026-10-08','phase':phase,
      'executionScope':'READ_ONLY_LOCAL_STATIC_VALIDATORS','sourceRoot':str(root),
      'sourceProvenance':'Exact preserved pre-update archive bytes' if phase=='before' else 'Current local document revision',
      'sourceArchiveSHA256':sha(HERE/'source-before-update.zip'),
      'aggregateStatus':'STATIC_VALIDATORS_PASS_WITH_CONFORMANCE_BASELINE_BLOCKED' if failures==0 and stable else 'STATIC_VALIDATION_FAILED_OR_CONCURRENT_SOURCE_CHANGE',
      'normalSkillPackages':13,'sharedPackages':1,'conformanceSuites':1,'executedPackageValidators':len(results),'packageValidatorPasses':sum(r['exitCode']==0 for r in results),
      'executedModelSchemaValidators':len(models),'modelSchemaPasses':sum(r['exitCode']==0 for r in models),'failedValidatorProcesses':failures,
      'pythonInterpreter':sys.executable,'pythonVersion':sys.version,'dependencyRoot':str(DEPS),
      'dependencies':{n:importlib.metadata.version(n) for n in ('jsonschema','referencing')},
      'dependencyResolution':'Requested slither-venv lacks these dependencies; explicitly appended pre-existing local Python 3.12 site-packages per child process. No installation or global environment mutation.',
      'initialPreflight':'Earlier orchestration stopped with PackageNotFoundError(jsonschema) before producing results. This rerun uses existing dependency path; that dependency error is not a model failure.',
      'sourceFilesHashed':len(before),'sourceFilesUnchanged':not changed,'changedSourceFiles':changed,
      'results':results,'modelSchemaResults':models,
      'notRun':[{'validator':str(root/'Skill'/'caem-dispute-assurance'/'scripts'/'validate_assurance_ir.py'),'status':'NOT_RUN_NO_INPUT','reason':'No actual claim/evidence/finding/package assurance instance provided; fixture rows are not such instances.'}],
      'conformanceBaseline':{'path':str(historical),'sha256':sha(historical),**baseline},
      'currentLocalConformanceReport':current_conformance,
      'limitations':['A passing fixture validator checks descriptions and invariant constants; it does not execute an agent or transform each fixture input into its expected output.','JSON Schema conformance does not establish business semantics, valid authorization, signatures, runtime binding, or TimePolicy correctness.','The historical conformance baseline remains BLOCKED, package identity BLOCKED and runtimeVerified=false. A local folder does not resolve duplicate upstream package identity.','No RPC, transactions, signing, messages, secret access, source-doc modification, or dependency installation performed by this runner.']
    }
    dest=HERE/('static-validation-before.json' if phase=='before' else 'static-validation-after.json')
    dest.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if phase=='before':
        (HERE/'static-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'report':str(dest),'status':report['aggregateStatus'],'packagePasses':report['packageValidatorPasses'],'modelPasses':report['modelSchemaPasses'],'sourceUnchanged':report['sourceFilesUnchanged'],'failures':[{'package':r['package'],'model':r.get('model'),'stderr':r['stderr'],'stdout':r['stdout']} for r in results+models if r['exitCode']!=0]},ensure_ascii=False))
    raise SystemExit(0 if failures==0 and stable else 1)

if __name__=='__main__':
    main()
