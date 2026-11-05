"""Exercise the live runner against an explicitly local Anvil fork; never sends to BSC."""
import argparse
import json
import subprocess
import time
import urllib.request
from live_common import Context, ROOT, HERE, credentials, save
from run_live import fund

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--evidence',default='fork-rehearsal.json')
    args=parser.parse_args()
    private=ROOT/'.audit-tools/testnet-deployment-20261008'
    secret=credentials()
    with (private/'anvil-private.log').open('w',encoding='utf-8') as log:
        manifest=json.loads((HERE/'deployment-manifest.json').read_text())
        process=subprocess.Popen(['C:/Tool/foundry/anvil.exe','--fork-url','https://bsc-testnet-rpc.publicnode.com',
            '--fork-block-number',str(manifest['deploymentToBlock']),
            '--host','127.0.0.1','--port','18545','--chain-id','97','--silent'],stdout=log,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(40):
                try:
                    req=urllib.request.Request('http://127.0.0.1:18545',json.dumps({'jsonrpc':'2.0','id':1,'method':'eth_chainId','params':[]}).encode(),{'Content-Type':'application/json'})
                    with urllib.request.urlopen(req,timeout=1) as r: assert json.load(r)['result']=='0x61'
                    break
                except Exception: time.sleep(.5)
            ctx=Context(args.evidence,rpc_url='http://127.0.0.1:18545')
            ctx.record['scope']='LOCAL_ANVIL_FORK_REHEARSAL_ONLY_NOT_LIVE_BSC_TRANSACTIONS'
            def local_wait(timestamp):
                if timestamp>ctx.now():
                    ctx.rpc('evm_setNextBlockTimestamp',[timestamp])
                    ctx.rpc('evm_mine',[])
            ctx.wait_until=local_wait
            def local_finalize():
                assert all(t.get('status')=='MINED_SUCCESS' for t in ctx.record['transactions'])
                assert all(c['pass'] for c in ctx.record['checks'])
                ctx.record['status']='LOCAL_REHEARSAL_PASS'
                save(ctx.evidence,ctx.record)
            ctx.finalize=local_finalize
            # Fund and test through local JSON-RPC only. No public-chain send endpoint is used.
            fund(ctx)
            ctx.record.pop('status',None)
            import live_scenarios
            live_scenarios.run(ctx)
            ctx.finalize()
            print(json.dumps({'forkRehearsal':'PASS','transactions':len(ctx.record['transactions']),'checks':len(ctx.record['checks'])}),flush=True)
        except Exception as exc:
            if 'ctx' in locals():
                ctx.record['status']='FAILED_LOCAL_REHEARSAL'
                ctx.record['errorType']=type(exc).__name__
                detail=exc.error.get('data') if hasattr(exc,'error') else str(exc)
                ctx.record['failure']=detail
                save(ctx.evidence,ctx.record)
            print(json.dumps({'forkRehearsal':'FAILED','errorType':type(exc).__name__,'detail':detail if 'detail' in locals() else 'Local startup failed'}),flush=True)
            return 1
        finally:
            process.terminate()
            process.wait(timeout=15)
    return 0

if __name__=='__main__': raise SystemExit(main())
