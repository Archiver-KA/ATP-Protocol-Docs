"""Read-only, offline schema-boundary evidence; never run or authorize business actions."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
import sys
sys.path.append('C:/Users/proje/AppData/Local/Programs/Python/Python312/Lib/site-packages')
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT=Path('C:/Sinera/SINERA-DOC')
HERE=Path(__file__).resolve().parent
ATOM=ROOT/'Skill'/'caem-atomizer'/'assets'/'schemas'
FORM=ROOT/'Skill'/'caem-form-planner'/'assets'/'schemas'
SHARED=ROOT/'caem-commercial-shared'/'schemas'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def validator(folder,name,formats=False):
    registry=Registry()
    for p in folder.glob('*.schema.json'):
        d=json.loads(p.read_text(encoding='utf-8'))
        r=Resource.from_contents(d)
        registry=registry.with_resource(p.name,r)
        if d.get('$id'):registry=registry.with_resource(d['$id'],r)
    schema=json.loads((folder/name).read_text(encoding='utf-8'))
    return Draft202012Validator(schema,registry=registry,format_checker=FormatChecker() if formats else None)

def allkeys(d):
    out=[]
    if isinstance(d,dict):
        out+=list(d.get('properties',{}))
        for v in d.values():out+=allkeys(v)
    elif isinstance(d,list):
        for v in d:out+=allkeys(v)
    return sorted(set(out))

files=sorted([* (ROOT/'Skill').rglob('*.schema.json'),*SHARED.glob('*.schema.json')])
inventory=[]
for p in files:
    d=json.loads(p.read_text(encoding='utf-8'))
    inventory.append({'path':str(p),'sha256':sha(p),'title':d.get('title'),'rootAdditionalProperties':d.get('additionalProperties','DEFAULT_TRUE'),'required':d.get('required',[]),'properties':list(d.get('properties',{})),'recursivePropertyNames':allkeys(d)})
(HERE/'schema-inventory.json').write_text(json.dumps({'scope':'User-supplied Skill plus caem-commercial-shared only; not all Sinera schemas/specs','schemaCount':len(inventory),'schemas':inventory},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

empty={'caemIrVersion':'0.2','intentId':'','source':{},'principals':[],'objects':[],'candidateAtoms':[],'relations':[],'ambiguities':[],'assumptions':[],'materializationBlockers':[],'status':'MATERIALIZABLE'}
candidate={'id':'A1','obligorRef':'MISSING_BUYER','obligeeRef':'MISSING_SELLER','objectRef':'MISSING_OBJECT','quantity':{'mode':'EXACT','value':{'untyped':'quantity'}},'consideration':{'mode':'EXACT','value':-999},'time':{'deadline':'not-a-date'},'authority':{'status':'UNKNOWN'},'materializationStatus':'MATERIALIZABLE','blockers':['UNRESOLVED_AUTHORITY']}
duplicate=deepcopy(empty)
duplicate['intentId']='probe-only'
duplicate['candidateAtoms']=[deepcopy(candidate),deepcopy(candidate)]
duplicate['relations']=[{'id':'R1','type':'REQUIRES','fromRef':'A1','toRef':'A1'},{'id':'R1','type':'MATERIALIZES_AFTER','fromRef':'A1','toRef':'DANGLING'}]
form_schema=json.loads((FORM/'form-plan-package.schema.json').read_text(encoding='utf-8'))
form={}
for name in form_schema['required']:
    spec=form_schema['properties'][name]
    if 'const' in spec:form[name]=spec['const']
    elif spec.get('type')=='array':form[name]=[]
form.update(packageId='PROBE',requestId='PROBE',domain='SERVICE_OFFER',form={'formId':'F','title':'Schema-boundary probe','purpose':'offline validation only','sourceFormRefs':['SOURCE_NOT_RESOLVED']},lifecycle={'initialState':'NOT_IN_STATES','states':['DRAFT'],'transitions':[{'actionId':'ACT','fromStates':['NO_SUCH_STATE'],'toState':'NO_SUCH_DESTINATION','intent':'candidate-submit','authorityEffect':'NONE','policyRefs':['MISSING_POLICY']}]},actionIntents=[{}],integrationHandoffs=[{}],sourceRefs=['SOURCE_NOT_RESOLVED'],prohibitedEffects=['NO_ATP_STATE_MUTATION'])
offer={'recordId':'O','sourceRefs':[],'unknowns':[],'assumptions':[],'authorityEffect':'NONE','recordClass':'CANDIDATE','counterpartyRef':'','terms':{}}
source={'sourceRefId':'S','sourceType':'OTHER','locator':'offline:probe','retrievedAt':'yesterday','controlClass':'UNKNOWN'}
badrelation={'id':'R','type':'AUTOMATIC_TRANSFER','fromRef':'A','toRef':'B'}
badform=deepcopy(form);badform['backendCommand']={}
specs=[
 ('CAEM_EMPTY_MATERIALIZABLE',ATOM,'caem-ir.schema.json',empty,True,False,'Empty graph and empty intentId are schema-valid; this is not an executable plan.'),
 ('CANDIDATE_UNSAFE_MATERIALIZABLE',ATOM,'candidate-atom.schema.json',candidate,True,False,'EXACT values are untyped/unbounded; status is not conditioned on known authority, blocker absence or resolved refs.'),
 ('CAEM_DUPLICATE_DANGLING_CYCLIC_REFS',ATOM,'caem-ir.schema.json',duplicate,True,False,'Duplicate IDs, dangling refs and self-dependency pass structural validation.'),
 ('FORM_UNRESOLVED_WORKFLOW_REFS',FORM,'form-plan-package.schema.json',form,True,False,'Lifecycle membership, policy refs and typed action/handoff payloads are not enforced by this schema.'),
 ('CANDIDATE_OFFER_EMPTY_TERMS',SHARED,'candidate-offer.schema.json',offer,True,False,'Candidate shell can omit approvalState and contain empty terms; authorityEffect remains NONE.'),
 ('SOURCE_DATETIME_NO_FORMAT_CHECKER',SHARED,'source-ref.schema.json',source,True,False,'format is not asserted by the default jsonschema validator constructor; runtime must enable it explicitly where required.'),
 ('SOURCE_DATETIME_WITH_AVAILABLE_FORMAT_CHECKER',SHARED,'source-ref.schema.json',source,'date-time' not in FormatChecker().checkers,True,'FormatChecker enforces only installed formats: date-time support requires its optional dependency; inspect the recorded available formats.'),
 ('RELATION_UNKNOWN_ENUM',ATOM,'relation.schema.json',badrelation,False,False,'Control: fixed relation vocabulary is enforced.'),
 ('FORM_UNKNOWN_TOP_PROPERTY',FORM,'form-plan-package.schema.json',badform,False,False,'Control: closed top-level form package rejects unknown backendCommand field.'),
]
results=[]
for name,folder,filename,instance,expected,formats,meaning in specs:
    errors=list(validator(folder,filename,formats).iter_errors(instance))
    accepted=not errors
    results.append({'id':name,'schema':str(folder/filename),'schemaSHA256':sha(folder/filename),'accepted':accepted,'expectedAccepted':expected,'probePassed':accepted==expected,'formatCheckerEnabled':formats,'meaning':meaning,'instance':instance,'errors':[{'path':'/'.join(map(str,e.path)),'message':e.message} for e in errors]})
report={'scope':'OFFLINE_SCHEMA_BEHAVIOR_ONLY','status':'PROBES_MATCH_EXPECTATIONS' if all(r['probePassed'] for r in results) else 'UNEXPECTED_SCHEMA_RESULT','interpretation':'Accepted adversarial examples identify boundaries of analytical schemas, not permission to execute them and not vulnerabilities in ATP. No business/domain runtime was executed.','validatorSetup':'Draft202012Validator with local Registry; no FormatChecker except explicit control. Same default setup as validate_caem_ir.py.','availableFormatCheckers':sorted(FormatChecker().checkers),'firstRunObservation':'The explicit FormatChecker control also accepted yesterday because this environment has no date-time checker dependency. The first-run evidence is retained; expected outcome is now conditional on actual installed format support. No dependency was installed.','results':results,'sourceFilesUnchanged':all(sha(Path(i['path']))==i['sha256'] for i in inventory)}
(HERE/'schema-boundary-probes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'schemaCount':len(inventory),'probes':len(results),'status':report['status'],'acceptedCases':[r['id'] for r in results if r['accepted']],'sourceFilesUnchanged':report['sourceFilesUnchanged']},ensure_ascii=False))
raise SystemExit(0 if report['status']=='PROBES_MATCH_EXPECTATIONS' and report['sourceFilesUnchanged'] else 1)
