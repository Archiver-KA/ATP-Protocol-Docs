"""Explicit BSC97 transaction scenarios; imported and executed by live_driver only.

This module never loads keys or connects to RPC by itself. The caller supplies the
reviewed Context. Expected failures are eth_call only; every successful mutation
is a mined transaction recorded by Context. Core creation is never paused.
"""
import json
from eth_abi import decode, encode
from eth_utils import keccak
from live_common import save

ZERO = bytes(32)
ADDRESS_ZERO = '0x' + '00' * 20
INTENT = '(bytes32,address,address,address,address,bytes32,uint256,address,uint256,uint8,uint8,bytes32,bytes32,bytes32,bytes32,bytes32,bytes32,uint64,uint256)'
TIME = '(uint64,uint64,uint64,uint64)'
ASSET = '(bytes32,uint8)'
RESOLUTION = '(uint8,bytes32,bytes32,uint64)'
REVISION = '(uint8,uint64,uint64,uint64)'
DECISION = '(uint8,uint16,uint256,uint256,uint256,uint256,bytes32)'
SIGNER = '(address,bytes)'
TERMS = '(address,address,bytes32,bytes32,address,address,bytes32,bytes32,bytes32,bytes32,bytes32,uint8,uint64,uint64,uint64,uint64,uint64,uint64,uint64,uint64,uint256,uint8,uint64,uint64,uint256,uint256,uint256,uint256,uint256,uint256,uint256)'
RECEIPT = '(bytes32,bytes32,address,address,bytes32,bytes32,uint256,uint8,bool,address,uint8,address,uint8,uint16,bytes32,bytes32,bytes32,uint64,uint64,uint64,bytes32,bool)'
CASE = '(bytes32,bytes32,bytes32,bytes32,bytes32,bytes32,bytes32,uint64,uint8,uint8,address,address,address,address,address,address,uint64,uint64,uint64,bytes32,bytes32,bytes32,bytes32,bytes32,bytes32,address,address,address,uint64,uint64,bytes32,address,bytes32,bytes32)'
ESCROW = '(bytes32,address,address,address,address,address,uint256,bool)'
FEE = '(bytes32,address,address,uint256,bool)'
META = '(string,bytes32,uint32,(uint256,address,uint256,bytes32),bytes32[])'
CREATE_TYPES = (INTENT, TIME, ASSET, RESOLUTION, 'bytes', 'bytes', 'bytes', 'bytes')
CREATE = 'createAndEscrow(' + ','.join(CREATE_TYPES) + ')'
CONSENSUS_TYPES = ('bytes32', 'uint8', DECISION, 'bytes32', 'bytes32', 'uint64', SIGNER, SIGNER)
CONSENSUS = 'finalizeDisputeByConsensus(' + ','.join(CONSENSUS_TYPES) + ')'


def b32(value):
    return bytes.fromhex(value.removeprefix('0x')) if isinstance(value, str) else value


def selector(signature):
    return '0x' + keccak(text=signature)[:4].hex()


def checkpoint_encode(value):
    if isinstance(value, bytes):
        return {'__bytes__':value.hex()}
    if isinstance(value, tuple):
        return {'__tuple__':[checkpoint_encode(v) for v in value]}
    if isinstance(value, list):
        return [checkpoint_encode(v) for v in value]
    if isinstance(value, dict):
        return {k:checkpoint_encode(v) for k,v in value.items()}
    return value


def checkpoint_decode(value):
    if isinstance(value, dict):
        if set(value)=={'__bytes__'}:return bytes.fromhex(value['__bytes__'])
        if set(value)=={'__tuple__'}:return tuple(checkpoint_decode(v) for v in value['__tuple__'])
        return {k:checkpoint_decode(v) for k,v in value.items()}
    if isinstance(value, list):return [checkpoint_decode(v) for v in value]
    return value


class Scenarios:
    def __init__(self, ctx):
        self.c = ctx
        self.config = b32(ctx.manifest['configId'])
        self.core = ctx.resolve('AtomCore')
        self.buyer = ctx.accounts['buyer'].address
        self.seller = ctx.accounts['seller'].address
        self.delegate = ctx.accounts['delegate'].address
        self.profile = keccak(text='ATP_BSC97_REDEPLOY_20261008')
        self.sequence = ctx.now() * 1000
        self.atoms = []
        self.assets = []
        self.fees = []
        self.tokens = [ctx.resolve('SIN'), ctx.inputs['ATP_USDT'], ctx.inputs['ATP_USDC']]
        restored=ctx.record.get('scenarioCheckpoint')
        if restored:
            state=checkpoint_decode(restored)
            self.c.check('checkpoint deployment matches current Core',state['core'].lower()==self.core.lower() and state['config']==self.config)
            for name in ('atoms','assets','fees','sequence','units','authority'):
                setattr(self,name,state[name])
        else:
            self.units = {t.lower(): max(10_000, 10 ** self.read(t, 'decimals()', returns=('uint8',))) for t in self.tokens}
            self.authority = self.read('ArbitrationCaseManager', 'authorityProfileHash()', returns=('bytes32',))
        ctx.record.setdefault('scenarioAtoms', [])
        ctx.record.setdefault('scenarioGroups', [])
        self.c.check('AtomCore creation remains unpaused before live scenarios', not self.read('AtomCore', 'paused()', returns=('bool',)))

    def checkpoint(self):
        self.c.record['scenarioCheckpoint']=checkpoint_encode({name:getattr(self,name) for name in ('core','config','atoms','assets','fees','sequence','units','authority')})
        save(self.c.evidence,self.c.record)

    def recover_finalizations(self):
        """Read-only reconciliation after loading the same Context evidence.

        Interrupted groups are deliberately not replayed automatically. Their
        recorded Atom/action receipts let the operator finish exactly that step.
        This reconciles a mined finalization whose post-transaction checks failed.
        """
        for atom in self.atoms:
            if atom.get('finalized') or self.status(atom)[0]!=4:continue
            data=self.read('AtomCore','receiptData(bytes32)',('bytes32',),(atom['id'],),(RECEIPT,))
            topic='0x'+keccak(text='AtomFinalized(bytes32,uint8,bytes32,uint8,address,bytes32,uint256,uint256,uint256,uint256,uint256)').hex()
            matches=[]
            for transaction in self.c.record['transactions']:
                receipt=transaction.get('receipt')
                if receipt and any(log['address'].lower()==self.core.lower() and len(log['topics'])>1 and log['topics'][0].lower()==topic.lower() and b32(log['topics'][1])==atom['id'] for log in receipt['logs']):
                    matches.append(receipt)
            self.c.check(atom['label']+': recover unique mined finalization',len(matches)==1)
            self.finalized(atom,matches[0],data[10],data[12],data[13])
        self.checkpoint()

    def read(self, target, signature, types=(), values=(), returns=()):
        result = self.c.call(target, signature, types, values, returns)
        return result[0] if len(returns) == 1 else result

    def reject(self, label, role, target, signature, types=(), values=(), error=None):
        return self.c.expect_revert(label, role, target, signature, types, values, selector(error) if error else None)

    def stamp(self, receipt):
        return int(self.c.rpc('eth_getBlockByNumber', [receipt['blockNumber'], False])['timestamp'], 16)

    def status(self, atom):
        return self.c.call('AtomCore', 'atomStatus(bytes32)', ('bytes32',), (atom['id'],), ('uint8','uint8','bytes32','uint8'))

    def assert_state(self, atom, state, outcome=0):
        actual = self.status(atom)
        self.c.check(atom['label'] + ': state/outcome/config', actual[:3] == (state, outcome, self.config), {'state':actual[0], 'outcome':actual[1]})

    def approve(self):
        for i, token in enumerate(self.tokens):
            amount = self.units[token.lower()] * (50 if i == 0 else 5)
            self.c.check('buyer token funding ' + token, self.read(token,'balanceOf(address)',('address',),(self.buyer,),('uint256',)) >= amount)
            self.c.send('approve buyer escrow ' + token, 'buyer', token, 'approve(address,uint256)', ('address','uint256'), (self.c.resolve('EscrowVault'), amount))
        self.c.check('delegate SIN funding', self.read('SIN','balanceOf(address)',('address',),(self.delegate,),('uint256',)) >= self.units[self.tokens[0].lower()] * 5)
        self.c.send('approve delegate SIN escrow', 'delegate', 'SIN', 'approve(address,uint256)', ('address','uint256'), (self.c.resolve('EscrowVault'), self.units[self.tokens[0].lower()] * 5))

    def create(self, label, token=None, acceptance=1, completion=0, duration=0, challenge=90,
               acceptance_window=90, reacceptance_window=90, disputed=False, negotiation=90,
               asset=None, disposition=0, session=None, executor=None):
        token = token or self.tokens[0]
        self.sequence += 1
        time = (acceptance_window, reacceptance_window, duration, challenge)
        asset_policy = (asset['id'], disposition) if asset else (ZERO, 0)
        resolution = (2, self.authority, keccak(text='ATP_BSC97_TEST_ARBITRATION_AGREEMENT'), negotiation) if disputed else (1, ZERO, ZERO, 0)
        tp = self.read('IntentValidator', 'hashTimePolicy(' + TIME + ')', (TIME,), (time,), ('bytes32',))
        ap = self.read('IntentValidator', 'hashAssetPolicy(' + ASSET + ')', (ASSET,), (asset_policy,), ('bytes32',))
        rp = self.read('IntentValidator', 'hashResolutionPolicy(' + RESOLUTION + ')', (RESOLUTION,), (resolution,), ('bytes32',))
        fee = self.read('SettlementFeePolicy','snapshotHash(address)',('address',),(token,),('bytes32',))
        obj = asset['object'] if asset else keccak(text=label + str(self.sequence))
        role = 'delegate' if session else 'buyer'
        payer = executor or (self.delegate if session else self.buyer)
        intent = (self.profile,self.buyer,self.seller,payer,self.buyer,obj,10 if asset else 0,token,self.units[token.lower()],acceptance,completion,tp,ap,rp,fee,ZERO,self.config,self.c.now()+300,self.sequence)
        atom_id = self.read('IntentValidator','atomIdFor(address,address,uint256)',('address','address','uint256'),(self.core,self.buyer,self.sequence),('bytes32',))
        sig = b''
        if acceptance == 0:
            digest = self.read('IntentValidator','hashIntentDigest(address,'+INTENT+')',('address',INTENT),(self.core,intent),('bytes32',))
            sig = self.c.sign('seller',digest)
        if session:
            types = ('bytes32',INTENT,TIME,ASSET,RESOLUTION,'bytes','bytes','bytes')
            values = (session,intent,time,asset_policy,resolution,sig,b'',b'')
            signature = 'createAndEscrowWithSession(' + ','.join(types) + ')'
        else:
            types = CREATE_TYPES
            values = (intent,time,asset_policy,resolution,b'',sig,b'',b'')
            signature = CREATE
        if executor:
            calldata=bytes.fromhex(self.c.data(signature,types,values)[2:])
            self.reject(label+': only designated operator can create','seller',executor,'executeCreate(bytes,uint256)',('bytes','uint256'),(calldata,intent[8]),'UnauthorizedOperator(address)')
            self.reject(label+': exact approval bound required','delegate',executor,'executeCreate(bytes,uint256)',('bytes','uint256'),(calldata,intent[8]+1),'ApprovalAmountMismatch(uint256,uint256)')
            receipt=self.c.send(label+': executor create','delegate',executor,'executeCreate(bytes,uint256)',('bytes','uint256'),(calldata,intent[8]))
        else:
            receipt = self.c.send(label+': create','delegate' if session else 'buyer','AtomCore',signature,types,values)
        created = self.stamp(receipt)
        atom = {'id':atom_id,'label':label,'token':token,'gross':intent[8],'time':time,'created':created,
                'deadline':created+acceptance_window,'challengeDeadline':created+duration+challenge,
                'quantity':intent[6],'asset':asset,'disposition':disposition,'intent':intent,'createSignature':signature,
                'createTypes':types,'createValues':values,'resolutionHash':rp,'completion':completion}
        self.atoms.append(atom)
        self.c.record['scenarioAtoms'].append({'label':label,'atomId':'0x'+atom_id.hex(),'token':token,'grossRaw':str(atom['gross']),'creationHash':receipt['transactionHash']})
        self.checkpoint()
        self.assert_state(atom,0 if acceptance else 2)
        escrow = self.read('EscrowVault','escrowOf(bytes32)',('bytes32',),(atom_id,),(ESCROW,))
        self.c.check(label+': exact escrow recorded',escrow[0]==self.config and escrow[2].lower()==token.lower() and escrow[6]==atom['gross'] and not escrow[7])
        return atom

    def action(self, atom, name, role='buyer', extra_types=(), extra_values=()):
        types = ('bytes32',)+tuple(extra_types)
        signature = name+'('+','.join(types)+')'
        receipt=self.c.send(atom['label']+': '+name,role,'AtomCore',signature,types,(atom['id'],)+tuple(extra_values))
        if name.startswith('accept'):
            atom['activated']=self.stamp(receipt)
            atom['challengeDeadline']=atom['activated']+atom['time'][2]+atom['time'][3]
        atom.setdefault('actions',[]).append({'name':name,'role':role,'extraTypes':extra_types,'extraValues':extra_values,'receipt':receipt})
        self.checkpoint()
        return receipt

    def finalized(self, atom, receipt, route, outcome=1, share=10000):
        self.assert_state(atom,4,outcome)
        data=self.read('AtomCore','receiptData(bytes32)',('bytes32',),(atom['id'],),(RECEIPT,))
        self.c.check(atom['label']+': final receipt route',data[10]==route and data[12]==outcome and data[13]==share and data[-1],{'route':data[10],'outcome':data[12]})
        topic='0x'+keccak(text='AtomFinalized(bytes32,uint8,bytes32,uint8,address,bytes32,uint256,uint256,uint256,uint256,uint256)').hex()
        logs=[x for x in receipt['logs'] if x['address'].lower()==self.core.lower() and x['topics'][0].lower()==topic.lower() and b32(x['topics'][1])==atom['id']]
        self.c.check(atom['label']+': one finalization event',len(logs)==1)
        event=decode(['uint8','address','bytes32','uint256','uint256','uint256','uint256','uint256'],bytes.fromhex(logs[0]['data'][2:]))
        gross=atom['gross']; seller_gross=gross*share//10000
        if route >= 6:
            rate=500 if route==6 else 1500
            held=gross*rate//10000; seller_fee=seller_gross*rate//10000
            expected=(gross-seller_gross-held+seller_fee,seller_gross-seller_fee,0,0,held)
        else:
            rate=150 if atom['token'].lower()==self.tokens[0].lower() else 250
            fee=seller_gross*rate//10000
            expected=(gross-seller_gross,seller_gross-fee,fee//2,fee-fee//2,0)
        self.c.check(atom['label']+': exact settlement and conservation',event[3:]==expected and sum(event[3:])==gross,{'buyerOut':str(event[3]),'sellerOut':str(event[4]),'companyFee':str(event[5]),'ecosystemFee':str(event[6]),'heldDisputeFee':str(event[7])})
        self.c.check(atom['label']+': settled escrow',self.read('EscrowVault','escrowOf(bytes32)',('bytes32',),(atom['id'],),(ESCROW,))[-1])
        self.c.check(atom['label']+': solvent vault',self.read('EscrowVault','isSolvent(address)',('address',),(atom['token'],),('bool',)))
        for kind,amount in enumerate(expected[2:]):
            if amount:
                claim=self.read('EscrowVault','feeClaimOf(bytes32,uint8)',('bytes32','uint8'),(atom['id'],kind),(FEE,))
                self.c.check(atom['label']+': fee liability '+str(kind),claim[3]==amount and not claim[4])
                if not any(old[0]['id']==atom['id'] and old[1]==kind for old in self.fees):
                    self.fees.append((atom,kind,amount,claim[2]))
        atom['finalized']=True
        atom['route']=route
        self.c.record['scenarioAtoms'][-1 if self.atoms[-1] is atom else self.atoms.index(atom)]['finalizationRoute']=route
        self.checkpoint()
        return data

    def asset(self,label):
        obj=keccak(text=label+str(self.sequence)); aid=self.read('AssetRegistry','assetIdFor(address,bytes32)',('address','bytes32'),(self.seller,obj),('bytes32',))
        self.c.send(label+': create asset','seller','AssetRegistry','createAsset(bytes32,uint256,uint256,uint256)',('bytes32','uint256','uint256','uint256'),(obj,100,1,1))
        item={'id':aid,'object':obj,'label':label};self.assets.append(item);self.checkpoint();return item

    def lifecycle(self):
        for index,token in enumerate(self.tokens):
            a=self.create(('SIN','USDT','USDC')[index]+' normal acceptance',token=token)
            if index==0:
                self.reject('seller-only acceptance','buyer','AtomCore','acceptOriginal(bytes32)',('bytes32',),(a['id'],),'UnauthorizedRoot(address,address)')
                self.reject('pending timeout deadline protected','delegate','AtomCore','executeTimeout(bytes32)',('bytes32',),(a['id'],),'DeadlineNotReached(uint64)')
                self.reject('intent replay rejected','buyer','AtomCore',a['createSignature'],a['createTypes'],a['createValues'],'IntentAlreadyConsumed(bytes32)')
            self.action(a,'acceptOriginal','seller');self.assert_state(a,2)
            if index==0:
                self.reject('seller cannot confirm as buyer','seller','AtomCore','confirmCompletion(bytes32)',('bytes32',),(a['id'],),'UnauthorizedRoot(address,address)')
                self.reject('dispute disabled policy enforced','buyer','AtomCore','openDispute(bytes32)',('bytes32',),(a['id'],),'InvalidIntent()')
                self.reject('active pending-cancel rejected','buyer','AtomCore','cancelPending(bytes32)',('bytes32',),(a['id'],),'InvalidState(uint8)')
            r=self.action(a,'confirmCompletion');self.finalized(a,r,1)
        for root in ('buyer','seller'):
            a=self.create('pending cancellation by '+root)
            self.finalized(a,self.action(a,'cancelPending',root),4,4,0)
        a=self.create('revision accepted')
        terms=(0,0,90,self.c.now()+180)
        self.action(a,'proposeRevision','seller',(REVISION,),(terms,));self.assert_state(a,1)
        self.reject('seller cannot reaccept buyer terms','seller','AtomCore','acceptRevision(bytes32)',('bytes32',),(a['id'],),'UnauthorizedRoot(address,address)')
        self.action(a,'acceptRevision');self.assert_state(a,2)
        self.finalized(a,self.action(a,'confirmCompletion'),1)
        a=self.create('revision cancelled')
        self.action(a,'proposeRevision','seller',(REVISION,),((0,0,90,self.c.now()+180),))
        self.finalized(a,self.action(a,'cancelPending','seller'),4,4,0)

    def timeouts(self):
        a=self.create('pending acceptance timeout',acceptance_window=20)
        self.c.wait_until(a['deadline'])
        self.finalized(a,self.action(a,'executeTimeout','delegate'),5,5,0)
        b=self.create('pending revision timeout',reacceptance_window=20)
        r=self.action(b,'proposeRevision','seller',(REVISION,),((0,0,90,self.c.now()+180),))
        self.c.wait_until(self.stamp(r)+20)
        self.finalized(b,self.action(b,'executeTimeout','delegate'),5,5,0)
        c=self.create('active TIMEOUT_ONLY batch',acceptance=0,completion=2,challenge=25)
        self.reject('TIMEOUT_ONLY rejects manual completion','buyer','AtomCore','confirmCompletion(bytes32)',('bytes32',),(c['id'],),'InvalidIntent()')
        self.c.wait_until(c['challengeDeadline'])
        r=self.c.send('TimeExecutor batch eligible/finalized/unknown','delegate','TimeExecutor','executeBatch(bytes32[])',('bytes32[]',),([c['id'],a['id'],keccak(text='unknown-live-atom')],))
        self.finalized(c,r,3)
        events=[x for x in r['logs'] if x['address'].lower()==self.c.resolve('TimeExecutor').lower()]
        values=[decode(['bool','bool','bytes'],bytes.fromhex(x['data'][2:])) for x in events]
        self.c.check('TimeExecutor preserves partial successes',[(v[0],v[1]) for v in values]==[(True,True),(False,False),(False,False)])

    def asset_dispositions(self):
        for disposition in (1,2,3,4):
            inv=self.asset('disposition '+str(disposition))
            a=self.create('asset disposition '+str(disposition),acceptance=0,asset=inv,disposition=disposition)
            self.c.check(a['label']+': asset lock',self.read('AssetRegistry','lockedQuantity(bytes32)',('bytes32',),(a['id'],),('uint256',))==10)
            self.finalized(a,self.action(a,'confirmCompletion'),1)
            state=self.read('AssetRegistry','assetOf(bytes32)',('bytes32',),(inv['id'],),('(address,uint256,uint256,uint256,uint256,uint256,uint256,uint256,uint256)',))
            expected={1:(90,0,10,0,0),2:(90,0,0,10,0),3:(100,0,0,0,0),4:(90,0,0,0,10)}[disposition]
            self.c.check(a['label']+': asset conservation',state[2:7]==expected and sum(state[2:7])==state[1])

    def role_for_wallet(self,wallet):
        owner=self.read(wallet,'owner()',returns=('address',))
        matches=[r for r,a in self.c.accounts.items() if a.address.lower()==owner.lower()]
        self.c.check('authority owner available '+wallet,len(matches)==1,{'owner':owner})
        return matches[0]

    def wallet_execute(self,label,wallet,target,signature,types,values):
        data=bytes.fromhex(self.c.data(signature,types,values)[2:])
        return self.c.send(label,self.role_for_wallet(wallet),wallet,'execute(address,uint256,bytes)',('address','uint256','bytes'),(self.c.resolve(target),0,data))

    def decision(self,label,outcome,quantity=0):
        share={1:10000,2:0,3:4000}[outcome]
        return (outcome,share,quantity if outcome!=2 else 0,0,quantity if outcome==2 else 0,0,keccak(text=label+str(self.sequence)))

    def consensus_package(self,a,route,outcome):
        decision=self.decision(a['label'],outcome,a['quantity'])
        evidence=keccak(text='live-evidence-'+a['label']);context=keccak(text='live-context-'+a['label']);expiry=self.c.now()+300
        dh=self.read('ArbitrationCaseManager','hashDecision('+DECISION+')',(DECISION,),(decision,),('bytes32',))
        digest=self.read('ArbitrationCaseManager','hashConsensusApproval(bytes32,uint8,bytes32,bytes32,bytes32,uint64)',('bytes32','uint8','bytes32','bytes32','bytes32','uint64'),(a['id'],route,dh,evidence,context,expiry),('bytes32',))
        if route==1:
            first=(self.buyer,self.c.sign('buyer',digest));second=(self.seller,self.c.sign('seller',digest))
        else:
            approval=self.read('ArbitrationCaseManager','sineraApprovalAuthority()',returns=('address',))
            first=(approval,self.c.sign(self.role_for_wallet(approval),digest))
            root='buyer' if route==2 else 'seller';second=(self.c.accounts[root].address,self.c.sign(root,digest))
        return (a['id'],route,decision,evidence,context,expiry,first,second)

    def consensus_finish(self,a,route,outcome,negative=False):
        values=self.consensus_package(a,route,outcome)
        if negative:
            if route==1:
                bad=list(values);bad[-1]=values[-2]
                self.reject('duplicate consensus signer rejected','buyer','AtomCore',CONSENSUS,CONSENSUS_TYPES,tuple(bad),'DuplicateSigner(address)')
                bad=list(values);bad[-1]=(self.seller,b'')
                self.reject('invalid consensus signature rejected','buyer','AtomCore',CONSENSUS,CONSENSUS_TYPES,tuple(bad),'InvalidSignature(address)')
            else:
                self.reject('mixed consensus requires execution authority','buyer','AtomCore',CONSENSUS,CONSENSUS_TYPES,values,'UnauthorizedSubmitter(address)')
        if route==1:
            receipt=self.c.send(a['label']+': bilateral consensus','delegate','AtomCore',CONSENSUS,CONSENSUS_TYPES,values)
        else:
            execution=self.read('ArbitrationCaseManager','sineraExecutionAuthority()',returns=('address',))
            receipt=self.wallet_execute(a['label']+': authority consensus',execution,'AtomCore',CONSENSUS,CONSENSUS_TYPES,values)
        self.finalized(a,receipt,route+5,outcome,values[2][1])
        summary=self.read('ArbitrationCaseManager','caseSummary(bytes32)',('bytes32',),(a['id'],),(CASE,))
        self.c.check(a['label']+': case consumed and trace committed',summary[8]==3 and summary[9]==route and summary[29]>=2 and summary[30]!=ZERO)
        self.reject(a['label']+': consensus replay rejected','buyer','AtomCore',CONSENSUS,CONSENSUS_TYPES,values,'InvalidState(uint8)')

    def disputes(self):
        for route in (1,2,3):
            for outcome in (1,2,3):
                a=self.create('consensus route '+str(route)+' outcome '+str(outcome),acceptance=0,disputed=True,negotiation=300)
                self.action(a,'openDispute','buyer' if outcome!=2 else 'seller');self.assert_state(a,3)
                self.consensus_finish(a,route,outcome,negative=outcome==1)

    def arbitration(self):
        a=self.create('arbitration advance filing and bilateral refund',acceptance=0,disputed=True,negotiation=25,duration=20)
        self.reject('execution deadline protects dispute opening','buyer','AtomCore','openDispute(bytes32)',('bytes32',),(a['id'],),'DeadlineNotReached(uint64)')
        self.c.wait_until(a['created']+20)
        self.action(a,'openDispute');self.assert_state(a,3)
        self.reject('outsider cannot file during negotiation','delegate','ArbitrationCaseManager','submitFilingNotice(bytes32,bytes32)',('bytes32','bytes32'),(a['id'],keccak(text='filing')),'InvalidCasePhase(bytes32,uint8)')
        summary=self.read('ArbitrationCaseManager','caseSummary(bytes32)',('bytes32',),(a['id'],),(CASE,))
        self.c.check('award preparation fixed at 14 days after negotiation',summary[18]-summary[17]==14*86400,{'negotiationDeadline':summary[17],'awardEligibleAt':summary[18]})
        award_types=('bytes32',DECISION,'bytes32','bytes32','uint64','bytes')
        self.reject('award cannot execute before 14-day preparation','delegate','AtomCore','finalizeDisputeByAward('+','.join(award_types)+')',award_types,(a['id'],self.decision('early award',2),keccak(text='award evidence'),keccak(text='award context'),self.c.now()+300,b''),'AwardNotEligible(uint64)')
        self.c.wait_until(summary[17])
        receipt=self.c.send('TimeExecutor advances dispute without finalizing','delegate','TimeExecutor','execute(bytes32)',('bytes32',),(a['id'],))
        self.assert_state(a,3)
        events=[x for x in receipt['logs'] if x['address'].lower()==self.c.resolve('TimeExecutor').lower()]
        value=decode(['bool','bool','bytes'],bytes.fromhex(events[0]['data'][2:]))
        self.c.check('dispute timeout is non-terminal success',value[:2]==(True,False))
        self.c.check('case phase ARBITRATION',self.read('ArbitrationCaseManager','phaseOf(bytes32)',('bytes32',),(a['id'],),('uint8',))==2)
        for route in (2,3):
            values=self.consensus_package(a,route,2)
            self.reject('mixed route '+str(route)+' closed after negotiation','buyer','AtomCore',CONSENSUS,CONSENSUS_TYPES,values,'ConsensusRouteClosed(uint8,uint64)')
        filing=keccak(text='live buyer filing')
        self.reject('outsider filing rejected','delegate','ArbitrationCaseManager','submitFilingNotice(bytes32,bytes32)',('bytes32','bytes32'),(a['id'],filing),'UnauthorizedFiler(address)')
        for role in ('buyer','seller'):
            fh=filing if role=='buyer' else keccak(text='live seller filing')
            self.c.send('arbitration '+role+' filing',role,'ArbitrationCaseManager','submitFilingNotice(bytes32,bytes32)',('bytes32','bytes32'),(a['id'],fh))
        self.reject('filing cannot be replayed','buyer','ArbitrationCaseManager','submitFilingNotice(bytes32,bytes32)',('bytes32','bytes32'),(a['id'],filing),'FilingAlreadySubmitted(address)')
        case_authority=self.read('ArbitrationCaseManager','caseAuthority()',returns=('address',))
        self.wallet_execute('case authority attests filing',case_authority,'ArbitrationCaseManager','attestFiling(bytes32,bytes32,bytes32)',('bytes32','bytes32','bytes32'),(a['id'],filing,keccak(text='live proceeding')))
        self.consensus_finish(a,1,2)

    def session(self,root,mask,resolution_hash,delegate_address=None):
        token=self.tokens[0];role_address=self.c.accounts[root].address
        terms=(role_address,delegate_address or self.delegate,self.config,self.profile,token,self.seller if root=='buyer' else self.buyer,ZERO,ZERO,ZERO,ZERO,resolution_hash,7,1,120,1,120,0,120,1,120,mask,1,self.c.now()+1200,0,self.units[token.lower()]*2,0,self.units[token.lower()]*5,0,1 if root=='seller' else 0,0,0)
        epoch=self.read('DelegationManager','rootEpoch(address)',('address',),(role_address,),('uint256',))
        nonce=self.read('DelegationManager','nextSessionNonce(address)',('address',),(role_address,),('uint256',))
        sid=self.read('DelegationManager','computeSessionId('+TERMS+',uint256,uint256)',(TERMS,'uint256','uint256'),(terms,epoch,nonce),('bytes32',))
        self.c.send(root+' delegation session action mask '+str(mask),root,'DelegationManager','createSession('+TERMS+')',(TERMS,),(terms,))
        self.c.record.setdefault('scenarioSessions',[]).append({'root':root,'sessionId':'0x'+sid.hex(),'actionMask':mask})
        self.checkpoint()
        self.c.check(root+' session active',self.read('DelegationManager','isSessionActive(bytes32)',('bytes32',),(sid,),('bool',)))
        return sid

    def delegation(self):
        resolution_hash=self.read('IntentValidator','hashResolutionPolicy('+RESOLUTION+')',(RESOLUTION,),((1,ZERO,ZERO,0),),('bytes32',))
        seller_session=self.session('seller',2|4,resolution_hash)
        buyer_session=self.session('buyer',1|8|16,resolution_hash)
        a=self.create('delegated seller acceptance and buyer completion',completion=1,session=buyer_session)
        self.action(a,'acceptOriginalWithSession','delegate',('bytes32',),(seller_session,));self.assert_state(a,2)
        self.finalized(a,self.action(a,'confirmCompletionWithSession','delegate',('bytes32',),(buyer_session,)),2)
        self.c.check('delegated create consumes exactly gross spend',self.read('DelegationManager','lifetimeSpent(bytes32)',('bytes32',),(buyer_session,),('uint256',))==a['gross'])
        b=self.create('delegated seller revision and buyer reacceptance',completion=1)
        self.action(b,'proposeRevisionWithSession','delegate',('bytes32',REVISION),(seller_session,(1,0,90,self.c.now()+180)));self.assert_state(b,1)
        self.action(b,'acceptRevisionWithSession','delegate',('bytes32',),(buyer_session,));self.assert_state(b,2)
        self.finalized(b,self.action(b,'confirmCompletionWithSession','delegate',('bytes32',),(buyer_session,)),2)
        c=self.create('revoked delegate fallback to root',acceptance=0,completion=1)
        self.c.send('buyer revokes live delegate session','buyer','DelegationManager','revokeSession(bytes32)',('bytes32',),(buyer_session,))
        self.reject('revoked session completion rejected','delegate','AtomCore','confirmCompletionWithSession(bytes32,bytes32)',('bytes32','bytes32'),(c['id'],buyer_session),'SessionInactive(bytes32)')
        self.finalized(c,self.action(c,'confirmCompletion'),1)
        self.c.send('seller revokes live delegate session','seller','DelegationManager','revokeSession(bytes32)',('bytes32',),(seller_session,))

    def executor(self):
        token=self.tokens[0];unit=self.units[token.lower()]
        salt=keccak(text='ATP_BSC97_EXECUTOR_'+str(self.sequence))
        args=(self.buyer,self.delegate,token,salt)
        predicted=self.read('SessionExecutorFactory','predictExecutor(address,address,address,bytes32)',('address','address','address','bytes32'),args,('address',))
        resolution_hash=self.read('IntentValidator','hashResolutionPolicy('+RESOLUTION+')',(RESOLUTION,),((1,ZERO,ZERO,0),),('bytes32',))
        sid=self.session('buyer',1,resolution_hash,delegate_address=predicted)
        types=('bytes32','address','address','bytes32');values=(sid,self.delegate,token,salt)
        self.reject('only root can deploy bound executor','seller','SessionExecutorFactory','createExecutor(bytes32,address,address,bytes32)',types,values,'UnauthorizedRoot(address,address)')
        self.c.send('deploy deterministic buyer session executor','buyer','SessionExecutorFactory','createExecutor(bytes32,address,address,bytes32)',types,values)
        self.c.record.setdefault('scenarioExecutors',[]).append({'address':predicted,'sessionId':'0x'+sid.hex(),'root':self.buyer,'operator':self.delegate})
        self.checkpoint()
        deployed=self.read('SessionExecutorFactory','executorForSession(bytes32)',('bytes32',),(sid,),('address',))
        self.c.check('deterministic executor matches predicted address',deployed.lower()==predicted.lower())
        for field,expected in (('root',self.buyer),('operator',self.delegate),('core',self.core),('settlementToken',token)):
            self.c.check('executor '+field+' binding',self.read(predicted,field+'()',returns=('address',)).lower()==expected.lower())
        self.c.check('executor session binding',self.read(predicted,'sessionId()',returns=('bytes32',))==sid)
        self.reject('duplicate clone deployment rejected','buyer','SessionExecutorFactory','createExecutor(bytes32,address,address,bytes32)',types,values,'ExecutorAlreadyExists(bytes32,address)')
        self.reject('executor refuses other Core entrypoints','delegate',predicted,'executeCreate(bytes,uint256)',('bytes','uint256'),(bytes.fromhex(self.c.data('confirmCompletion(bytes32)',('bytes32',),(ZERO,))[2:]),unit),'InvalidCoreSelector(bytes4)')
        self.c.send('fund executor working capital','buyer',token,'transfer(address,uint256)',('address','uint256'),(predicted,unit*2))
        a=self.create('SessionExecutor payer cancellation and capital sweep',session=sid,executor=predicted)
        escrow=self.read('EscrowVault','escrowOf(bytes32)',('bytes32',),(a['id'],),(ESCROW,))
        self.c.check('executor funds escrow with immutable buyer refund',escrow[3].lower()==self.buyer.lower() and escrow[4].lower()==predicted.lower() and escrow[5].lower()==self.buyer.lower())
        self.c.check('executor consumed exact gross and retained unused capital',self.read(token,'balanceOf(address)',('address',),(predicted,),('uint256',))==unit)
        for spender in (self.c.resolve('EscrowVault'),self.core):
            self.c.check('executor leaves no residual allowance '+spender,self.read(token,'allowance(address,address)',('address','address'),(predicted,spender),('uint256',))==0)
        self.c.check('executor delegation charges exact lifetime spend',self.read('DelegationManager','lifetimeSpent(bytes32)',('bytes32',),(sid,),('uint256',))==unit)
        before=self.read(token,'balanceOf(address)',('address',),(self.buyer,),('uint256',))
        self.finalized(a,self.action(a,'cancelPending'),4,4,0)
        after=self.read(token,'balanceOf(address)',('address',),(self.buyer,),('uint256',))
        self.c.check('executor-funded cancellation refunds root buyer directly',after-before==unit)
        self.reject('operator cannot sweep root capital','delegate',predicted,'sweepToRoot()',error='UnauthorizedRoot(address)')
        self.c.send('buyer sweeps unused executor capital','buyer',predicted,'sweepToRoot()')
        self.c.check('executor unused capital returned exactly',self.read(token,'balanceOf(address)',('address',),(self.buyer,),('uint256',))-after==unit and self.read(token,'balanceOf(address)',('address',),(predicted,),('uint256',))==0)
        self.c.send('buyer revokes executor session after test','buyer','DelegationManager','revokeSession(bytes32)',('bytes32',),(sid,))
        self.checkpoint()

    def permit(self):
        token=self.tokens[0];spender=self.c.resolve('EscrowVault')
        nonce=self.read(token,'nonces(address)',('address',),(self.buyer,),('uint256',))
        allowance=self.read(token,'allowance(address,address)',('address','address'),(self.buyer,spender),('uint256',))
        domain=self.read(token,'DOMAIN_SEPARATOR()',returns=('bytes32',));deadline=self.c.now()+300
        typehash=keccak(text='Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)')
        structure=keccak(encode(['bytes32','address','address','uint256','uint256','uint256'],[typehash,self.buyer,spender,allowance,nonce,deadline]))
        signed=self.c.sign('buyer',keccak(b'\x19\x01'+domain+structure))
        types=('address','address','uint256','uint256','uint8','bytes32','bytes32')
        values=(self.buyer,spender,allowance,deadline,signed[64],signed[:32],signed[32:64])
        signature='permit(address,address,uint256,uint256,uint8,bytes32,bytes32)'
        self.c.send('relay SIN EIP-2612 permit for existing escrow allowance','delegate',token,signature,types,values)
        self.c.check('SIN permit consumes nonce and preserves intended allowance',self.read(token,'nonces(address)',('address',),(self.buyer,),('uint256',))==nonce+1 and self.read(token,'allowance(address,address)',('address','address'),(self.buyer,spender),('uint256',))==allowance)
        self.reject('SIN permit signature replay rejected','delegate',token,signature,types,values,'ERC2612InvalidSigner(address,address)')
        expired=list(values);expired[3]=self.c.now()-1
        self.reject('SIN permit expiration enforced','delegate',token,signature,types,tuple(expired),'ERC2612ExpiredSignature(uint256)')
        self.checkpoint()

    def receipts_metadata(self):
        representatives={}
        for atom in self.atoms:
            if atom.get('finalized'):representatives.setdefault(atom['route'],atom)
        for route,a in sorted(representatives.items()):
            self.c.send('claim receipt route '+str(route),'delegate','ATPReceipt','claim(bytes32)',('bytes32',),(a['id'],))
            token_id=int.from_bytes(a['id'],'big')
            self.c.check('receipt owner route '+str(route),self.read('ATPReceipt','ownerOf(uint256)',('uint256',),(token_id,),('address',)).lower()==self.buyer.lower())
            self.c.check('receipt permanently locked route '+str(route),self.read('ATPReceipt','locked(uint256)',('uint256',),(token_id,),('bool',)))
        a=next(a for a in self.atoms if a.get('finalized'));token_id=int.from_bytes(a['id'],'big')
        self.reject('duplicate receipt claim rejected','delegate','ATPReceipt','claim(bytes32)',('bytes32',),(a['id'],),'ReceiptAlreadyClaimed(bytes32)')
        self.reject('soulbound receipt cannot transfer','buyer','ATPReceipt','transferFrom(address,address,uint256)',('address','address','uint256'),(self.buyer,self.seller,token_id),'ReceiptIsSoulbound(uint256)')
        key=self.read('ATPMetadataRegistry','atomKey(bytes32)',('bytes32',),(a['id'],),('bytes32',))
        for revision in (1,2):
            document=json.dumps({'schemaVersion':1,'purpose':'BSC testnet transaction validation','atomId':'0x'+a['id'].hex(),'revision':revision},separators=(',',':'))
            metadata=('data:application/json,'+document,keccak(text=document),1,(0,ADDRESS_ZERO,0,ZERO),[])
            if revision==1:
                self.reject('delegate metadata publisher rejected','delegate','ATPMetadataRegistry','publish(bytes32,uint64,'+META+')',('bytes32','uint64',META),(a['id'],0,metadata),'UnauthorizedPublisher(address)')
            self.c.send('buyer metadata revision '+str(revision),'buyer','ATPMetadataRegistry','publish(bytes32,uint64,'+META+')',('bytes32','uint64',META),(a['id'],revision-1,metadata))
            self.c.check('metadata revision persisted '+str(revision),self.read('ATPMetadataRegistry','latestRevision(bytes32,address)',('bytes32','address'),(key,self.buyer),('uint64',))==revision)
        self.reject('stale metadata revision rejected','buyer','ATPMetadataRegistry','publish(bytes32,uint64,'+META+')',('bytes32','uint64',META),(a['id'],0,metadata),'UnexpectedRevision(uint64,uint64)')

    def claim_fees(self):
        for atom,kind,amount,recipient in self.fees:
            claim=self.read('EscrowVault','feeClaimOf(bytes32,uint8)',('bytes32','uint8'),(atom['id'],kind),(FEE,))
            if claim[-1]:
                self.c.check(atom['label']+': previously mined fee claim '+str(kind),claim[3]==amount)
                continue
            before=self.read(atom['token'],'balanceOf(address)',('address',),(recipient,),('uint256',))
            self.c.send(atom['label']+': claim fee '+str(kind),'delegate','EscrowVault','claimFee(bytes32,uint8)',('bytes32','uint8'),(atom['id'],kind))
            after=self.read(atom['token'],'balanceOf(address)',('address',),(recipient,),('uint256',))
            claim=self.read('EscrowVault','feeClaimOf(bytes32,uint8)',('bytes32','uint8'),(atom['id'],kind),(FEE,))
            self.c.check(atom['label']+': fee paid exactly '+str(kind),after-before==amount and claim[-1])
            self.checkpoint()
        if self.fees:
            atom,kind,_,_=self.fees[0]
            self.reject('paid fee cannot be claimed twice','delegate','EscrowVault','claimFee(bytes32,uint8)',('bytes32','uint8'),(atom['id'],kind),'FeeClaimAlreadyPaid(bytes32,uint8)')

    def final_checks(self):
        for module,method in (('AtomCore','activeAtomsForConfig'),('EscrowVault','activeEscrowsForConfig'),('EscrowVault','activeFeeClaimsForConfig'),('AssetRegistry','activeLocksForConfig')):
            value=self.read(module,method+'(bytes32)',('bytes32',),(self.config,),('uint256',))
            self.c.check(module+': no outstanding '+method,value==0,{'value':value})
        for token in self.tokens:
            self.c.check('vault no accounted liabilities '+token,self.read('EscrowVault','totalAccounted(address)',('address',),(token,),('uint256',))==0)
            self.c.check('vault solvent at completion '+token,self.read('EscrowVault','isSolvent(address)',('address',),(token,),('bool',)))
        self.c.check('AtomCore creation remains unpaused after all scenarios',not self.read('AtomCore','paused()',returns=('bool',)))
        self.c.record['liveScopeLimitations']=['Successful arbitration award requires the immutable 14-day preparation window and is covered by local Foundry time-warp tests; live runner proves early rejection.', 'Expected failures were simulated with eth_call and are explicitly identified as such.']


def run(ctx, groups=None):
    scenarios=Scenarios(ctx)
    default_groups=('approve','lifecycle','timeouts','asset_dispositions','disputes','arbitration','delegation','executor','permit','receipts_metadata','claim_fees','final_checks')
    if groups is None and ctx.record.get('scenarioActiveGroup'):
        raise RuntimeError('Interrupted group '+ctx.record['scenarioActiveGroup']+' requires read-only Scenarios.recover_finalizations() and explicit remaining-step reconciliation before group replay')
    groups=groups or default_groups
    for group in groups:
        if group in ctx.record['scenarioGroups']:continue
        ctx.record['scenarioActiveGroup']=group
        scenarios.checkpoint()
        getattr(scenarios,group)()
        ctx.record['scenarioGroups'].append(group)
        ctx.record.pop('scenarioActiveGroup',None)
        scenarios.checkpoint()
        ctx.check('scenario group completed: '+group,True)
        print(json.dumps({'scenarioGroup':group,'status':'PASS'}),flush=True)
    return scenarios
