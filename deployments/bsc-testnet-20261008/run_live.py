import argparse
import json
from eth_utils import keccak
from live_common import Context, HERE, save

def fund(ctx):
    requirements=[('SIN','buyer',50),('SIN','delegate',5),('ATP_USDT','buyer',5),('ATP_USDC','buyer',5)]
    for token,role,units in requirements:
        decimals=ctx.call(token,'decimals()',return_types=['uint8'])[0]
        target=ctx.accounts[role].address
        balance=ctx.call(token,'balanceOf(address)',['address'],[target],['uint256'])[0]
        required=units*10**decimals
        if balance<required:
            shortfall=required-balance
            available=ctx.call(token,'balanceOf(address)',['address'],[ctx.accounts['seller'].address],['uint256'])[0]
            ctx.check(token+' seller funding available',available>=shortfall,{'required':str(shortfall),'available':str(available)})
            ctx.send('fund '+role+' '+token,'seller',token,'transfer(address,uint256)',['address','uint256'],[target,shortfall])
        ctx.check(role+' '+token+' test balance',ctx.call(token,'balanceOf(address)',['address'],[target],['uint256'])[0]>=required)
    ctx.finalize()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['verify','fund','test'])
    parser.add_argument('--evidence')
    parser.add_argument('--verification-output')
    args=parser.parse_args()
    ctx=Context(args.evidence or {'verify':'verification-context.json','fund':'funding-results.json','test':'live-results.json'}[args.mode],
        rpc_url='https://bsc-testnet-rpc.publicnode.com')
    try:
        if args.mode=='verify':
            import verify_active
            result=verify_active.run(ctx,output=HERE/args.verification_output if args.verification_output else None)
            print(json.dumps({'verificationResult':result},default=str))
        elif args.mode=='fund':
            fund(ctx)
        else:
            import live_scenarios
            live_scenarios.run(ctx)
            ctx.check('Core creation stays enabled',ctx.call('AtomCore','paused()',return_types=['bool'])[0] is False)
            pause_topics=['0x'+keccak(text=s).hex() for s in ('Paused(address)','Unpaused(address)')]
            pause_logs=ctx.rpc('eth_getLogs',[{'address':ctx.resolve('AtomCore'),
                'fromBlock':hex(ctx.manifest['deploymentFromBlock']),'toBlock':'latest','topics':[pause_topics]}])
            ctx.check('No pause/unpause events from creation through live test completion',pause_logs==[])
            ctx.finalize()
    except Exception as exc:
        ctx.record['status']='STOPPED'
        ctx.record['errorType']=type(exc).__name__
        if hasattr(exc,'error'):
            error=exc.error
            data=error.get('data')
            ctx.record['revertData']=data if isinstance(data,str) and data.startswith('0x') else None
            detail='RPC rejected; raw provider details suppressed'
        else: detail=str(exc)
        ctx.record['failure']=detail
        save(ctx.evidence,ctx.record)
        print(json.dumps({'status':'STOPPED','errorType':type(exc).__name__,'detail':detail}),flush=True)
        raise SystemExit(1)

if __name__=='__main__': main()
