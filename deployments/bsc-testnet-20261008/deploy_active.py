"""Deploy exact dry-run transactions to chain 97, with creation enabled throughout."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from eth_utils import keccak
from live_common import Context, HERE, ROOT, credentials, save

PRIVATE=ROOT/'.audit-tools/testnet-deployment-20261008'
PROJECT=PRIVATE/'project'

def prepare():
    if PROJECT.exists(): raise RuntimeError('Frozen project already exists')
    PROJECT.mkdir(parents=True)
    for folder in ('src','lib','script'):
        shutil.copytree(ROOT/folder,PROJECT/folder)
    shutil.copy2(ROOT/'remappings.txt',PROJECT/'remappings.txt')
    source=(ROOT/'script/DeployATP.s.sol').read_text()
    original='        deployment.atomCore.pauseCreation();'
    assertion='        _require(d.atomCore.paused(), "core-creation-paused");'
    assert source.count(original)==source.count(assertion)==1
    source=source.replace(original,'        // User-authorized BSC97 run: creation remains enabled throughout deployment.')
    source=source.replace(assertion,'        _require(!d.atomCore.paused(), "core-creation-enabled");')
    source=source.replace('// No public creation is permitted between config activation and independent post-broadcast\n        // verification. Final governance must deliberately unpause the verified deployment.',
                          '// This frozen testnet runner intentionally omits the default creation pause.')
    (PROJECT/'script/DeployATP.s.sol').write_text(source,encoding='utf-8')
    cfg=(ROOT/'foundry.toml').read_text().replace('solc_version = "0.8.24"','solc = "C:/Users/proje/AppData/Roaming/svm/0.8.24/solc-0.8.24"')
    cfg=cfg.replace('[fmt]','build_info = true\nbuild_info_path = "out/build-info"\nextra_output = ["storageLayout"]\n\n[fmt]')
    (PROJECT/'foundry.toml').write_text(cfg,encoding='utf-8')
    shutil.copy2(ROOT/'deployments/bsc-testnet-v24/public-inputs.json',HERE/'public-inputs.json')
    bindings={str(p.relative_to(PROJECT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in PROJECT.rglob('*') if p.is_file()}
    save(HERE/'source-bindings.json',{'sourceSHA256':bindings,'change':'Frozen DeployATP script omits pauseCreation and asserts paused()==false. All src/ and lib/ bytes are unchanged. Original production script unchanged.',
        'gitHead':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()})
    print('Frozen active-creation testnet project prepared',flush=True)

def preflight(ctx):
    external={}
    for name,spec in ctx.document['externalContracts'].items():
        addr=ctx.inputs[name]
        code=ctx.rpc('eth_getCode',[addr,'latest'])
        observed='0x'+keccak(bytes.fromhex(code[2:])).hex()
        ctx.check(name+' reviewed runtime unchanged',observed==spec['runtimeKeccak256'])
        if 'decimals' in spec:
            ctx.check(name+' decimals',ctx.call(addr,'decimals()',return_types=['uint8'])[0]==spec['decimals'])
        else:
            ctx.check(name+' wallet owner',ctx.call(addr,'owner()',return_types=['address'])[0].lower()==ctx.inputs['ATP_ADMIN'].lower())
        external[name]={'address':addr,'runtimeKeccak256':observed}
    balances={}
    for name,acc in ctx.accounts.items():
        balances[name]={'address':acc.address,'balanceWei':str(int(ctx.rpc('eth_getBalance',[acc.address,'latest']),16)),
            'nonce':int(ctx.rpc('eth_getTransactionCount',[acc.address,'latest']),16),
            'pendingNonce':int(ctx.rpc('eth_getTransactionCount',[acc.address,'pending']),16)}
        ctx.check(name+' no pending transaction',balances[name]['nonce']==balances[name]['pendingNonce'])
    ctx.record['preflight']={'externalContracts':external,'accounts':balances,'latestBlock':ctx.rpc('eth_getBlockByNumber',['latest',False])['number']}
    save(ctx.evidence,ctx.record)
    print(json.dumps({'preflight':'PASS','accounts':balances}),flush=True)

def simulate():
    ctx=Context('deployment-preflight.json')
    preflight(ctx)
    secret=credentials()
    env={k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','PATH','PATHEXT','COMSPEC'}}
    env.update(ctx.inputs)
    env['DEPLOYER_PRIVATE_KEY']=secret['SMOKE_AI_DELEGATE_PRIVATE_KEY']
    env['BSC_TESTNET_RPC_URL']=secret['BSC_TESTNET_RPC_URL']
    env['FOUNDRY_PROFILE']='default'
    env['NO_COLOR']='1'
    command=['C:/Tool/foundry/forge.exe','script','script/DeployATP.s.sol:DeployATP','--root',str(PROJECT),'--rpc-url','bsc_testnet',
        '--sender',ctx.inputs['EXPECTED_DEPLOYER'],'--legacy','--offline','--no-storage-caching','--threads','2','--with-gas-price','100000000','--color','never','-vv']
    with (PRIVATE/'simulation-private.log').open('w',encoding='utf-8') as log:
        result=subprocess.run(command,cwd=PROJECT,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=1800)
    if result.returncode: raise RuntimeError('Forge simulation failed; inspect sanitized private diagnostics')
    artifact=json.loads((PROJECT/'broadcast/DeployATP.s.sol/97/dry-run/run-latest.json').read_text())
    assert int(artifact['chain'])==97
    txs=artifact['transactions']
    assert len(txs)==44
    assert sum(t['transactionType']=='CREATE' for t in txs)==15
    pause='0x'+keccak(text='pauseCreation()')[:4].hex()
    assert all(t['transaction'].get('input','').lower()!=pause for t in txs)
    assert all(t['transaction']['from'].lower()==ctx.inputs['EXPECTED_DEPLOYER'].lower() for t in txs)
    assert all(int(t['transaction'].get('value','0x0'),16)==0 for t in txs)
    public={'status':'SIMULATED','chainId':97,'creationPaused':False,'transactions':txs,
        'simulationSHA256':hashlib.sha256((PROJECT/'broadcast/DeployATP.s.sol/97/dry-run/run-latest.json').read_bytes()).hexdigest()}
    # The selected projection contains only public transaction fields, no logs or credentials.
    text=json.dumps(public)
    assert all(v not in text for k,v in secret.items())
    save(HERE/'deployment-simulation.json',public)
    budget=sum(int(t['transaction']['gas'],16) for t in txs)*100000000
    print(json.dumps({'simulation':'PASS','transactions':len(txs),'maximumGasCostWei':str(budget),'creates':[{'name':t['contractName'],'address':t['contractAddress']} for t in txs if t['transactionType']=='CREATE']}),flush=True)

def broadcast():
    ctx=Context('deployment-transactions.json')
    simulation=json.loads((HERE/'deployment-simulation.json').read_text())
    assert simulation['status']=='SIMULATED'
    bindings=json.loads((HERE/'source-bindings.json').read_text())['sourceSHA256']
    assert all(hashlib.sha256((PROJECT/p).read_bytes()).hexdigest()==digest for p,digest in bindings.items())
    preflight(ctx)
    modules={}
    for i,entry in enumerate(simulation['transactions']):
        tx=entry['transaction']
        receipt=ctx.send_data(f'deploy {i+1}/44 '+(entry.get('contractName') or '')+' '+(entry.get('function') or entry['transactionType']),
            'delegate',tx.get('to'),tx['input'],gas=int(tx['gas'],16),nonce=int(tx['nonce'],16))
        if entry['transactionType']=='CREATE':
            assert receipt['contractAddress'].lower()==entry['contractAddress'].lower()
            modules[entry['contractName']]=receipt['contractAddress']
    ctx.modules=modules
    modules['SessionExecutor']=ctx.call('SessionExecutorFactory','implementation()',return_types=['address'])[0]
    config='0x'+ctx.call('ProtocolConfigRegistry','activeConfigId()',return_types=['bytes32'])[0].hex()
    receipts=[r['receipt'] for r in ctx.record['transactions']]
    manifest={'schemaVersion':1,'protocolVersion':'2.4.0','chainId':97,
        'deploymentFromBlock':min(int(r['blockNumber'],16) for r in receipts),
        'deploymentToBlock':max(int(r['blockNumber'],16) for r in receipts),'configId':config,'modules':modules}
    save(HERE/'deployment-manifest.json',manifest)
    ctx.check('Core creation enabled after deployment',ctx.call('AtomCore','paused()',return_types=['bool'])[0] is False)
    ctx.finalize()
    print(json.dumps(manifest),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['prepare','simulate','broadcast'])
    args=parser.parse_args()
    try:
        {'prepare':prepare,'simulate':simulate,'broadcast':broadcast}[args.mode]()
    except Exception as exc:
        print(json.dumps({'status':'STOPPED','errorType':type(exc).__name__,'detail':str(exc) if not hasattr(exc,'error') else 'RPC rejected; raw provider details suppressed'}),flush=True)
        raise SystemExit(1)
