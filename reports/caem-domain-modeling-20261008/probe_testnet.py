"""Read-only probes against a finalized BSC Testnet snapshot. Never loads keys.

Synthetic eth_call simulation is not a signed authorization or a mined transaction.
Domain commercial terms stay UNKNOWN in models; fixtures below are technical only.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import copy
import hashlib
import json
import threading
import requests
from eth_abi import encode, decode
from eth_utils import keccak

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
DEPLOY=ROOT/'deployments/bsc-testnet-20261008'
RPC='https://bsc-testnet-rpc.publicnode.com'
MANIFEST=json.loads((DEPLOY/'deployment-manifest.json').read_text())
PREVIOUS=json.loads((DEPLOY/'active-deployment-verification-v3.json').read_text())
PUBLIC=json.loads((DEPLOY/'public-inputs.json').read_text())['inputs']
M=MANIFEST['modules']
BUYER='0xB43F3f31fae56C4e8C0be36EC6f84dD5B1571c14'
SELLER=PUBLIC['ATP_ADMIN']
ZERO=b'\0'*32
INTENT='(bytes32,address,address,address,address,bytes32,uint256,address,uint256,uint8,uint8,bytes32,bytes32,bytes32,bytes32,bytes32,bytes32,uint64,uint256)'
TP='(uint64,uint64,uint64,uint64)'
AP='(bytes32,uint8)'
RP='(uint8,bytes32,bytes32,uint64)'
FEE='(uint8,uint16,address,address,uint16,uint16,address)'
ALLOWED={'eth_chainId','eth_getBlockByNumber','eth_getCode','eth_call'}
LOCAL=threading.local()
COUNT=0
LOCK=threading.Lock()

class RpcError(Exception):
    def __init__(self, error):
        self.error=error
        super().__init__(json.dumps(error))

def rpc(method, params):
    global COUNT
    assert method in ALLOWED, 'Read-only RPC boundary'
    if not hasattr(LOCAL,'session'): LOCAL.session=requests.Session()
    with LOCK:
        COUNT+=1
        rid=COUNT
    r=LOCAL.session.post(RPC,json={'jsonrpc':'2.0','id':rid,'method':method,'params':params},timeout=45)
    r.raise_for_status()
    data=r.json()
    if 'error' in data: raise RpcError(data['error'])
    return data['result']

def hexbytes(value): return bytes.fromhex(value.removeprefix('0x'))
def call(to, signature, types=(), values=(), returns=(), sender=None):
    tx={'to':to,'data':'0x'+(keccak(text=signature)[:4]+encode(types,values)).hex()}
    if sender: tx['from']=sender
    result=rpc('eth_call',[tx,BLOCK['number']])
    return decode(returns,hexbytes(result)) if returns else result

def hstruct(decl, types, values):
    return keccak(encode(['bytes32',*types],[keccak(text=decl),*values]))

def htime(t):
    return hstruct('TimePolicy(uint64 acceptanceWindow,uint64 reacceptanceWindow,uint64 executionDuration,uint64 challengeWindow)', ['uint64']*4,t)

def hasset(a):
    return hstruct('AssetPolicy(bytes32 assetId,uint8 releaseDisposition)',['bytes32','uint8'],a)

def hresolution(r):
    return hstruct('ResolutionPolicy(uint8 openingMode,bytes32 authorityProfileHash,bytes32 arbitrationAgreementHash,uint64 negotiationWindow)', ['uint8','bytes32','bytes32','uint64'],r)

def safe(value):
    if isinstance(value,bytes): return '0x'+value.hex()
    if isinstance(value,(tuple,list)): return [safe(x) for x in value]
    if isinstance(value,dict): return {k:safe(v) for k,v in value.items()}
    return value

def save(name,value):
    (HERE/name).write_text(json.dumps(safe(value),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

assert int(rpc('eth_chainId',[]),16)==97
BLOCK=rpc('eth_getBlockByNumber',['finalized',False])
NOW=int(BLOCK['timestamp'],16)
REPORT={'status':'RUNNING','generatedAtUTC':datetime.now(timezone.utc).isoformat(),
        'chainId':97,'protocolVersion':'2.4.0','rpc':RPC,
        'block':{k:BLOCK[k] for k in ['number','hash','timestamp']},
        'scope':'FINALIZED_READ_ONLY_ETH_CALL_SYNTHETIC_FIXTURES',
        'transactionsBroadcast':0,'signaturesProduced':0,'commercialAuthorityGranted':False,
        'stateChecks':[],'positiveProbes':[],'negativeProbes':[],
        'limitations':['eth_call from an address simulates a caller; it proves neither key control nor commercial authority.',
                       'No new persistent Atom, escrow, or domain commercial transaction is created.',
                       'Domain legal, physical, metering, title and approval facts remain outside this runtime validation.',
                       'Creation simulation stops at PENDING_ACCEPTANCE; lifecycle coverage references the earlier separately recorded live/local suites.']}

def check(name,actual,expected):
    row={'name':name,'actual':actual,'expected':expected,'pass':actual==expected}
    REPORT['stateChecks'].append(row)
    if not row['pass']: raise AssertionError(name)

check('AtomCore.paused',call(M['AtomCore'],'paused()',returns=['bool'])[0],False)
check('AtomCore.version',call(M['AtomCore'],'protocolVersion()',returns=['string'])[0],'2.4.0')
check('activeAtomsForConfig.before',call(M['AtomCore'],'activeAtomsForConfig(bytes32)',['bytes32'],[hexbytes(MANIFEST['configId'])],['uint256'])[0],0)

def codecheck(item):
    name,address=item
    code=rpc('eth_getCode',[address,BLOCK['number']])
    return name,'0x'+keccak(hexbytes(code)).hex()

with ThreadPoolExecutor(max_workers=6) as pool:
    for name,code_hash in pool.map(codecheck,M.items()):
        check(name+'.runtimeHashMatchesDeploymentV3',code_hash,PREVIOUS['moduleCode'][name]['runtimeKeccak256'])

owners={}
for key in ['ATP_SINERA_APPROVAL_AUTHORITY','ATP_SINERA_EXECUTION_AUTHORITY','ATP_CASE_AUTHORITY']:
    owner=call(PUBLIC[key],'owner()',returns=['address'])[0]
    owners[key]={'address':PUBLIC[key],'owner':owner}
    check(key+'.owner',owner.lower(),SELLER.lower())
REPORT['authorityControllers']={'wallets':owners,'distinctControllerCount':len(set(x['owner'].lower() for x in owners.values())),
                                'rootSellerIsTheirController':True,'operationalSeparation':'NOT_ACHIEVED'}

fee=call(M['SettlementFeePolicy'],'snapshot(address)',['address'],[PUBLIC['ATP_USDT']],[FEE])[0]
fee_hash=call(M['SettlementFeePolicy'],'snapshotHash(address)',['address'],[PUBLIC['ATP_USDT']],['bytes32'])[0]
authority_hash=call(M['ArbitrationCaseManager'],'authorityProfileHash()',returns=['bytes32'])[0]
asset=(ZERO,0)
resolution=(2,authority_hash,keccak(text='SYNTHETIC_CAEM_TEST_ONLY_NOT_AN_ARBITRATION_AGREEMENT'),300)
check('assetHash.localVsContract',call(M['IntentValidator'],'hashAssetPolicy('+AP+')',[AP],[asset],['bytes32'])[0],hasset(asset))
check('resolutionHash.localVsContract',call(M['IntentValidator'],'hashResolutionPolicy('+RP+')',[RP],[resolution],['bytes32'])[0],hresolution(resolution))

def fixture(domain,index):
    t=(300,120,domain['fixtureExecutionDuration'],300)
    modelpath=HERE/domain['model']
    intent=[keccak(text='CAEM_TEST_ONLY:'+domain['domain']),BUYER,SELLER,BUYER,BUYER,
            keccak(text='SYNTHETIC_PAYABLE:'+domain['domain']),0,PUBLIC['ATP_USDT'],1_000_000,
            1,0,htime(t),hasset(asset),hresolution(resolution),fee_hash,
            keccak(modelpath.read_bytes()),hexbytes(MANIFEST['configId']),NOW+3600,
            int.from_bytes(keccak(text='READ_ONLY_CAEM_20261008:'+domain['domain']),'big')]
    return {'domain':domain['domain'],'intent':intent,'timePolicy':t,'assetPolicy':asset,
            'resolutionPolicy':resolution,'feeSnapshot':fee,
            'fixtureOnly':True,'testGrossValueRaw':1_000_000,
            'timeValuesAreCommercialRecommendations':False,
            'modelSHA256':hashlib.sha256(modelpath.read_bytes()).hexdigest()}

def validate(f):
    types=[INTENT,TP,AP,RP,FEE,'address','bytes','bytes','bytes','bytes']
    args=[f['intent'],f['timePolicy'],f['assetPolicy'],f['resolutionPolicy'],fee,
          f.get('actor',BUYER),f.get('buyerSignature',b''),b'',b'',b'']
    sig='validateDirect('+','.join(types)+')'
    return call(M['IntentValidator'],sig,types,args,['bytes32'],M['AtomCore'])[0]

def core_create(f):
    types=[INTENT,TP,AP,RP,'bytes','bytes','bytes','bytes']
    args=[f['intent'],f['timePolicy'],f['assetPolicy'],f['resolutionPolicy'],b'',b'',b'',b'']
    sig='createAndEscrow('+','.join(types)+')'
    return call(M['AtomCore'],sig,types,args,['bytes32'],BUYER)[0]

domains=json.loads((HERE/'domain-catalog.json').read_text(encoding='utf-8'))['domains']
fixtures=[fixture(d,i) for i,d in enumerate(domains)]
save('technical-fixtures.json',{'warning':'Synthetic eth_call inputs only. Not signed or authorized business terms.',
                              'pinnedBlock':REPORT['block'],'fixtures':fixtures})

def positive(f):
    atom=validate(f)
    simulated=core_create(f)
    assert atom==simulated
    untouched=call(M['AtomCore'],'consumedIntent(bytes32)',['bytes32'],[atom],['bool'])[0]
    assert untouched is False
    return {'domain':f['domain'],'validator':'PASS','createAndEscrowSimulation':'PASS',
            'simulatedAtomId':atom,'persisted':False,'consumedIntentAfterSimulation':untouched,
            'timePolicy':f['timePolicy'],'modelSHA256':f['modelSHA256']}

with ThreadPoolExecutor(max_workers=4) as pool:
    REPORT['positiveProbes']=list(pool.map(positive,fixtures))

negatives=[]
def bad(label,expected,mutator):
    f=copy.deepcopy(fixtures[0])
    mutator(f)
    negatives.append((label,expected,f))
def change_time(f,pos,value):
    t=list(f['timePolicy']);t[pos]=value;f['timePolicy']=tuple(t);f['intent'][11]=htime(t)
def change_resolution(f,pos,value):
    r=list(f['resolutionPolicy']);r[pos]=value;f['resolutionPolicy']=tuple(r);f['intent'][13]=hresolution(r)
bad('Zero grossValue','InvalidIntent()',lambda f:f['intent'].__setitem__(8,0))
bad('Refund redirected to seller','RootRefundRequired()',lambda f:f['intent'].__setitem__(4,SELLER))
bad('Payer not caller','UnauthorizedPayer(address,address)',lambda f:f['intent'].__setitem__(3,SELLER))
bad('Seller acceptanceWindow zero','InvalidIntent()',lambda f:change_time(f,0,0))
bad('Seller reacceptanceWindow zero','InvalidIntent()',lambda f:change_time(f,1,0))
bad('Challenge window zero','InvalidIntent()',lambda f:change_time(f,3,0))
bad('Lifecycle uint64 overflow','InvalidIntent()',lambda f:change_time(f,2,2**64-1))
bad('Physical quantity without registered asset policy','InvalidIntent()',lambda f:f['intent'].__setitem__(6,10))
bad('Time hash mismatch','InvalidPolicyHash()',lambda f:f['intent'].__setitem__(11,ZERO))
bad('Intent expires at equality','IntentExpired(uint64)',lambda f:f['intent'].__setitem__(17,NOW))
bad('Unsigned seller for immediate activation','InvalidRootSignature(address)',lambda f:f['intent'].__setitem__(9,0))
bad('Unsigned buyer when caller differs','InvalidRootSignature(address)',lambda f:f['intent'].__setitem__(1,'0x0000000000000000000000000000000000000123'))
# Preserve root-refund invariant so the last probe reaches buyer signature verification.
negatives[-1][2]['intent'][4]=negatives[-1][2]['intent'][1]
bad('Dispute mode UNSET','InvalidIntent()',lambda f:change_resolution(f,0,0))
bad('Authority profile mismatch','InvalidIntent()',lambda f:change_resolution(f,1,keccak(text='wrong authority')))
bad('Missing arbitration agreement hash','InvalidIntent()',lambda f:change_resolution(f,2,ZERO))
bad('Negotiation window zero','InvalidIntent()',lambda f:change_resolution(f,3,0))
bad('Root is approval authority','InvalidIntent()',lambda f:f['intent'].__setitem__(2,PUBLIC['ATP_SINERA_APPROVAL_AUTHORITY']))

def negative(item):
    label,expected,f=item
    try:
        validate(f)
    except RpcError as e:
        data=e.error.get('data','')
        if isinstance(data,dict): data=data.get('data',data.get('result',''))
        selector='0x'+keccak(text=expected)[:4].hex()
        assert isinstance(data,str) and data.startswith(selector),(label,expected,e.error)
        return {'name':label,'expectedError':expected,'selector':selector,'actualRevertData':data,'pass':True}
    raise AssertionError('Unexpected success: '+label)

with ThreadPoolExecutor(max_workers=4) as pool:
    REPORT['negativeProbes']=list(pool.map(negative,negatives))

check('AtomCore.paused.after',call(M['AtomCore'],'paused()',returns=['bool'])[0],False)
check('activeAtomsForConfig.after',call(M['AtomCore'],'activeAtomsForConfig(bytes32)',['bytes32'],[hexbytes(MANIFEST['configId'])],['uint256'])[0],0)
check('block.hash.stillCanonical',rpc('eth_getBlockByNumber',[BLOCK['number'],False])['hash'],BLOCK['hash'])
REPORT['rpcCalls']=COUNT
REPORT['scriptSHA256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
REPORT['manifestSHA256']=hashlib.sha256((DEPLOY/'deployment-manifest.json').read_bytes()).hexdigest()
REPORT['counts']={'stateChecks':len(REPORT['stateChecks']),'positiveDomainProbes':len(REPORT['positiveProbes']),
                  'expectedReverts':len(REPORT['negativeProbes'])}
REPORT['status']='PASS_WITHIN_READ_ONLY_SYNTHETIC_SCOPE'
save('testnet-readonly-results.json',REPORT)
print(json.dumps({'status':REPORT['status'],'block':int(BLOCK['number'],16),**REPORT['counts'],
                  'transactionsBroadcast':0,'rpcCalls':COUNT}))
