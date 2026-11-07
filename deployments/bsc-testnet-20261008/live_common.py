"""BSC testnet-only runner. Secrets remain in process memory; evidence is public."""
import hashlib
import json
import re
import time
import threading
import urllib.request
import requests
from datetime import datetime, timezone
from pathlib import Path

from eth_abi import encode, decode
from eth_account import Account
from eth_utils import keccak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2, default=lambda v: '0x' + v.hex() if isinstance(v, bytes) else str(v)) + '\n', encoding='utf-8')
    for attempt in range(30):
        try:
            tmp.replace(path)
            break
        except PermissionError:
            if attempt==29: raise
            time.sleep(0.1)

def credentials():
    selected = {}
    wanted = {'SMOKE_BUYER_PRIVATE_KEY','SMOKE_SELLER_PRIVATE_KEY','SMOKE_AI_DELEGATE_PRIVATE_KEY','BSC_TESTNET_RPC_URL'}
    for line in (ROOT / '.audit-tools/testnet-secrets/legacy-test-wallets.env').read_text(encoding='utf-8-sig').splitlines():
        name, sep, value = line.partition('=')
        name = name.strip()
        if sep and name in wanted:
            if name in selected:
                raise RuntimeError('Duplicate selected credential')
            selected[name] = value.strip().strip('\"\'')
    return selected

class RpcError(Exception):
    def __init__(self, error):
        self.error = error
        super().__init__('RPC request rejected')

class Context:
    def __init__(self, evidence='live-results.json', rpc_url=None):
        secret = credentials()
        self._url = rpc_url or secret['BSC_TESTNET_RPC_URL']
        self._http = threading.local()
        self._min_block = 0
        self.accounts = {r:Account.from_key(secret[n]) for r,n in (
            ('buyer','SMOKE_BUYER_PRIVATE_KEY'),('seller','SMOKE_SELLER_PRIVATE_KEY'),('delegate','SMOKE_AI_DELEGATE_PRIVATE_KEY'))}
        self.document = json.loads((HERE / 'public-inputs.json').read_text())
        self.inputs = self.document['inputs']
        assert self.accounts['seller'].address.lower() == self.inputs['ATP_ADMIN'].lower()
        assert self.accounts['delegate'].address.lower() == self.inputs['EXPECTED_DEPLOYER'].lower()
        self.modules = {}
        self.manifest = {}
        if (HERE / 'deployment-manifest.json').exists():
            self.manifest = json.loads((HERE / 'deployment-manifest.json').read_text())
            self.modules = self.manifest['modules']
        self.evidence = HERE / evidence
        if self.evidence.exists():
            raise RuntimeError('Evidence already exists; choose a fresh run filename')
        self.record = {'startedAtUTC':datetime.now(timezone.utc).isoformat(), 'chainId':97,
            'accounts':{r:a.address for r,a in self.accounts.items()}, 'transactions':[], 'checks':[]}
        self.record['toolingSHA256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in HERE.glob('*.py')}
        if self.manifest:
            self.record['manifestSHA256']=hashlib.sha256((HERE/'deployment-manifest.json').read_bytes()).hexdigest()
        self.check('BSC testnet chain ID', int(self.rpc('eth_chainId', []),16)==97)

    def rpc(self, method, params):
        try:
            if not hasattr(self._http,'session'):
                self._http.session=requests.Session()
            r=self._http.session.post(self._url,json={'jsonrpc':'2.0','id':1,'method':method,'params':params},
                headers={'User-Agent':'ATP-Testnet-Validation/1.0'},timeout=45)
            r.raise_for_status()
            value=r.json()
        except Exception:
            raise RuntimeError('RPC transport failed; endpoint suppressed') from None
        if 'error' in value:
            raise RpcError(value['error'])
        return value['result']

    def resolve(self, name):
        return self.modules.get(name, self.inputs.get(name, name))

    def data(self, signature, types=(), values=()):
        return '0x' + (keccak(text=signature)[:4] + encode(list(types), list(values))).hex()

    def call(self, target, signature, arg_types=(), values=(), return_types=()):
        raw = self.rpc('eth_call', [{'to':self.resolve(target),'data':self.data(signature,arg_types,values)},self.read_block()['number']])
        return decode(list(return_types), bytes.fromhex(raw[2:])) if return_types else raw

    def read_block(self):
        # Explicit block reads avoid provider caching of eth_call(..., latest).
        deadline=time.monotonic()+30
        while True:
            block=self.rpc('eth_getBlockByNumber',['latest',False])
            if int(block['number'],16)>=self._min_block: return block
            if time.monotonic()>deadline: raise RuntimeError('Read provider has not observed last mined transaction')
            time.sleep(.25)

    def check(self, label, condition, details=None):
        self.record['checks'].append({'label':label,'pass':bool(condition),'details':details})
        save(self.evidence,self.record)
        if not condition:
            raise RuntimeError('Check failed: ' + label)

    def sign(self, role, digest):
        if isinstance(digest,str): digest=bytes.fromhex(digest.removeprefix('0x'))
        return bytes(Account._sign_hash(digest, self.accounts[role].key).signature)

    def now(self):
        return int(self.read_block()['timestamp'],16)

    def wait_until(self, timestamp):
        if timestamp-self.now()>180:
            raise RuntimeError('Refusing long live wait')
        while self.now() < timestamp:
            time.sleep(2)

    def expect_revert(self,label,role,target,signature,arg_types=(),values=(),selector=None):
        tx={'from':self.accounts[role].address,'to':self.resolve(target),'data':self.data(signature,arg_types,values)}
        try:
            self.rpc('eth_call',[tx,self.read_block()['number']])
        except RpcError as error:
            data=error.error.get('data','')
            if isinstance(data,dict): data=data.get('data',data.get('result',''))
            # Only hex revert payloads, never provider prose, are exported.
            data=data if isinstance(data,str) and re.fullmatch(r'0x[0-9a-fA-F]*',data) else ''
            self.check(label,bool(data) and (selector is None or data.startswith(selector)),{'kind':'eth_call expected revert','revertData':data})
            return data
        self.check(label,False,{'kind':'eth_call unexpectedly succeeded'})

    def send(self,label,role,target,signature,arg_types=(),values=()):
        return self.send_data(label,role,self.resolve(target),self.data(signature,arg_types,values))

    def send_data(self,label,role,target,data,value=0,gas=None,nonce=None):
        if int(self.rpc('eth_chainId',[]),16)!=97: raise RuntimeError('Chain ID changed')
        account=self.accounts[role]
        latest=int(self.rpc('eth_getTransactionCount',[account.address,'latest']),16)
        pending=int(self.rpc('eth_getTransactionCount',[account.address,'pending']),16)
        if pending!=latest or (nonce is not None and nonce!=latest): raise RuntimeError('Nonce mismatch; reconcile before retry')
        call={'from':account.address,'data':data,'value':hex(value)}
        if target: call['to']=target
        estimated=int(self.rpc('eth_estimateGas',[call]),16)
        limit=gas or estimated*13//10+10000
        if limit<estimated: raise RuntimeError('Simulation gas too low')
        price=max(100000000,int(self.rpc('eth_gasPrice',[]),16))
        balance=int(self.rpc('eth_getBalance',[account.address,'latest']),16)
        if balance<limit*price+value: raise RuntimeError('Insufficient testnet gas balance')
        tx={'chainId':97,'nonce':latest,'gas':limit,'gasPrice':price,'value':value,'data':data}
        if target: tx['to']=Account.from_key(account.key).address if target.lower()==account.address.lower() else __import__('eth_utils').to_checksum_address(target)
        signed=account.sign_transaction(tx)
        txhash='0x'+signed.hash.hex()
        entry={'label':label,'role':role,'from':account.address,'to':target,'nonce':latest,'hash':txhash,
            'gasLimit':limit,'gasPriceWei':str(price),'valueWei':str(value),'input':data,'status':'SIGNED_PENDING_SUBMISSION'}
        self.record['transactions'].append(entry)
        save(self.evidence,self.record)
        returned=self.rpc('eth_sendRawTransaction',['0x'+signed.raw_transaction.hex()])
        if returned.lower()!=txhash.lower(): raise RuntimeError('RPC hash mismatch')
        entry['status']='SUBMITTED'
        save(self.evidence,self.record)
        deadline=time.monotonic()+150
        receipt=None
        while time.monotonic()<deadline:
            receipt=self.rpc('eth_getTransactionReceipt',[txhash])
            if receipt: break
            time.sleep(1)
        if not receipt: raise RuntimeError('Receipt timeout; reconcile before retry')
        entry['receipt']=receipt
        entry['status']='MINED_SUCCESS' if int(receipt['status'],16)==1 else 'MINED_REVERT'
        save(self.evidence,self.record)
        if int(receipt['status'],16)!=1: raise RuntimeError('Transaction reverted: '+label)
        self._min_block=max(self._min_block,int(receipt['blockNumber'],16))
        mined=self.rpc('eth_getTransactionByHash',[txhash])
        if (mined['input'].lower()!=data.lower() or int(mined['nonce'],16)!=latest or int(mined['value'],16)!=value
            or (mined.get('to') or '').lower()!=(target or '').lower() or mined['from'].lower()!=account.address.lower()):
            raise RuntimeError('Mined transaction mismatch')
        print(json.dumps({'transaction':label,'hash':txhash,'block':int(receipt['blockNumber'],16)}),flush=True)
        return receipt

    def finalize(self):
        if any(r.get('status')!='MINED_SUCCESS' or int(r.get('receipt',{}).get('status','0x0'),16)!=1 for r in self.record['transactions']):
            raise RuntimeError('Incomplete or failed transactions require reconciliation')
        if any(not r['pass'] for r in self.record['checks']):
            raise RuntimeError('Failed checks cannot be finalized as PASS')
        rows=[r for r in self.record['transactions'] if 'receipt' in r]
        if rows:
            maximum=max(int(r['receipt']['blockNumber'],16) for r in rows)
            deadline=time.monotonic()+180
            while True:
                final=self.rpc('eth_getBlockByNumber',['finalized',False])
                if int(final['number'],16)>=maximum: break
                if time.monotonic()>deadline: raise RuntimeError('Finality timeout')
                time.sleep(2)
            for row in rows:
                r=row['receipt']
                block=self.rpc('eth_getBlockByNumber',[r['blockNumber'],False])
                self.check('canonical receipt: '+row['label'],block['hash']==r['blockHash'])
                row['finalized']=True
            self.record['finalizedBlock']={k:final[k] for k in ('number','hash','timestamp')}
        self.record['status']='PASS_WITHIN_RECORDED_SCOPE'
        save(self.evidence,self.record)
