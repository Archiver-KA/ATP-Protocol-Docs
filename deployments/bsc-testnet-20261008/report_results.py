"""Render public, observed deployment/test results without loading credentials."""
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from eth_utils import keccak

HERE=Path(__file__).resolve().parent
def read(name): return json.loads((HERE/name).read_text(encoding='utf-8-sig'))
def cost(doc):
    return sum(int(r['receipt']['gasUsed'],16)*int(r['receipt']['effectiveGasPrice'],16) for r in doc.get('transactions',[]) if 'receipt' in r)
def main():
    manifest=read('deployment-manifest.json'); deploy=read('deployment-transactions.json')
    verify=read('active-deployment-verification-v3.json'); live=read('live-results.json'); funding=read('funding-results-v2.json')
    assert deploy['status']==live['status']==funding['status']=='PASS_WITHIN_RECORDED_SCOPE'
    assert verify['status']=='PASS'
    for document in (deploy,live,funding):
        assert all(t['status']=='MINED_SUCCESS' and int(t['receipt']['status'],16)==1 and t.get('finalized') is True for t in document['transactions'])
        assert len({t['hash'] for t in document['transactions']})==len(document['transactions'])
        assert all(c['pass'] for c in document['checks'])
    assert all(c['pass'] for c in verify['checks']) and len(verify['runtimeChecks'])==16
    assert live['scenarioGroups']==['approve','lifecycle','timeouts','asset_dispositions','disputes','arbitration','delegation','executor','permit','receipts_metadata','claim_fees','final_checks']
    assert (HERE/'local-validation/summary.json').exists(), 'Wait for complete local test evidence'
    local=read('local-validation/summary.json')
    assert local['status']=='PASS' and local['pass'] and local['forge']['passed']==367 and local['forge']['failed']==local['forge']['skipped']==0
    assert local['python']['totalTests']==140 and all(local['python'][k]['passed'] for k in ('metadata','deploymentTooling'))
    final_readback=read('final-readback.json')
    assert final_readback['status']=='PASS' and all(c['pass'] for c in final_readback['checks'])
    core=manifest['modules']['AtomCore']
    final_topic='0x'+keccak(text='AtomFinalized(bytes32,uint8,bytes32,uint8,address,bytes32,uint256,uint256,uint256,uint256,uint256)').hex()
    finalizations={}
    for tx in live['transactions']:
        for log in tx['receipt']['logs']:
            if log['address'].lower()==core.lower() and log['topics'][0].lower()==final_topic:
                finalizations[log['topics'][1].lower()]=tx['hash']
    rows=live['scenarioAtoms']
    assert len(rows)==len({a['atomId'] for a in rows})==28
    counts=Counter(x['finalizationRoute'] for x in rows)
    negatives=[x for x in live['checks'] if isinstance(x.get('details'),dict) and x['details'].get('kind')=='eth_call expected revert']
    lines=['# ATP v2.4 — BSC Testnet, 08/10/2026','',
        '**Kết quả: deploy mới và kiểm thử giao dịch đạt trong phạm vi bên dưới. Core mới luôn bật tạo Atom; không gửi lệnh pause/unpause.**','',
        f'- Chain ID: **97**. Core: [{core}](https://testnet.bscscan.com/address/{core}).',
        f'- Config ID: `{manifest["configId"]}`.',
        f'- Deploy: **{len(deploy["transactions"])} giao dịch**, 16 module, block {manifest["deploymentFromBlock"]}–{manifest["deploymentToBlock"]}; receipt thành công, đã finalized.',
        f'- Test live: **{len(live["transactions"])} giao dịch**, **{len(rows)} Atom**, **{len(live["checks"])} kiểm tra**, **{len(negatives)} trường hợp từ chối qua eth_call**.',
        '- Giao dịch mong đợi lỗi được kiểm tra bằng eth_call; không tính là giao dịch lỗi đã gửi lên chain.',
        '- Kết thúc trên deployment/config mới: không còn Atom/escrow/fee claim/asset lock đang hoạt động; số dư và nghĩa vụ Vault được đối chiếu.',
        '', '## Chi phí testnet','', '| Hạng mục | tBNB gas |','|---|---:|']
    for name,doc in [('Deploy',deploy),('Cấp token thử',funding),('Kiểm thử live',live)]:
        lines.append(f'| {name} | {Decimal(cost(doc))/Decimal(10**18):.10f} |')
    lines.append(f'| **Tổng** | **{Decimal(cost(deploy)+cost(funding)+cost(live))/Decimal(10**18):.10f}** |')
    lines+=['','## Kiểm thử local','',
        '- **367/367 test Solidity**, 23 suites, 0 fail, 0 skip; gồm seller delegation 27/27, AwardAuthority 19/19 và CaseManager 37/37.',
        '- Hai invariant: mỗi test 256 runs × depth 128 = 32.768 calls, 0 revert; soak 2/2.',
        '- **140/140 test Python** (21 metadata + 119 deployment tooling); `forge fmt --check` đạt.',
        '- Test chạy bằng cached bytecode đã đối chiếu toàn bộ source trong compiler metadata và cấu hình solc 0.8.24/optimizer 500/viaIR/Cancun. Cache ABI-only được phục hồi có backup; lần compile mới dư thừa được dừng sau khi full suite đạt. Không tuyên bố full test bytecode đã được build mới trong lượt này.',
        '', '## Phạm vi đã thử','',
        '- SIN, USDT, USDC: ký/nhận điều khoản, escrow, hoàn tất, phí và claim phí.',
        '- Hủy pending bởi buyer/seller; sửa điều khoản, chấp nhận lại, hủy và hết hạn.',
        '- Timeout pending/active, TIMEOUT_ONLY, batch có phần tử không hợp lệ.',
        '- Tranh chấp: buyer–seller, Sinera–buyer, Sinera–seller; mỗi route gồm RELEASE, REFUND, SPLIT.',
        '- Tài sản: entitlement, consumption, unlock, burn và bảo toàn số lượng.',
        '- Delegation buyer/seller, thu hồi session, SessionExecutor clone/payer/refund/sweep và allowance về 0.',
        '- SIN permit: nonce, replay, expiry; receipt soulbound; metadata revision.',
        '- Trọng tài: mở tranh chấp, chuyển pha, filing buyer/seller, attestation, chặn award sớm, sau đó refund bằng đồng thuận.',
        '', '**Giới hạn:** award thành công trên BSC chưa được chạy vì hợp đồng buộc chờ 14 ngày sau thời hạn đàm phán. Các nhánh award và nhiều điều kiện biên khác được kiểm tra local. Các kiểm tra này không phải khẳng định audit bảo mật hay sẵn sàng mainnet.',
        '', '## Kiểm chứng deployment','',
        '- So sánh đầy đủ runtime của 16 module, gồm immutable và metadata compiler, với source snapshot.',
        '- Kiểm tra trạng thái ban đầu, cấu hình, token, treasury và module backlinks tại block deployment đã finalized.',
        '- Tái dựng lịch sử quyền của 6 module AccessControl và xác nhận deployer đã bỏ quyền.',
        '- 573 kiểm tra trạng thái/quyền đạt. Snapshot cuối tại block finalized '+str(int(final_readback['block']['number'],16))+' đạt thêm 16 kiểm tra, gồm số dư thực tế SIN/USDT/USDC trong Vault đều bằng 0.',
        '- External token và ba authority wallet được tái sử dụng sau khi kiểm tra runtime/owner. Ba authority wallet cùng một owner; đây là cấu hình test, không phải ba bên độc lập.',
        '', '## Ma trận Atom live','', '| Tình huống | Route | Tạo | Kết thúc |','|---|---:|---|---|']
    for a in rows:
        h=finalizations.get(a['atomId'].lower())
        assert h, 'Missing finalization for '+a['label']
        lines.append(f'| {a["label"]} | {a["finalizationRoute"]} | [tx](https://testnet.bscscan.com/tx/{a["creationHash"]}) | [tx](https://testnet.bscscan.com/tx/{h}) |')
    lines+=['','## Địa chỉ mới','', '| Module | Địa chỉ BSC Testnet |','|---|---|']
    for name,address in manifest['modules'].items(): lines.append(f'| {name} | [{address}](https://testnet.bscscan.com/address/{address}) |')
    lines+=['','## Các lần chạy công cụ được giữ lại','',
        '- Bản kiểm chứng đầu tiên dừng ở khác biệt CRLF/LF; bản sửa đối chiếu exact compiler input và chỉ chấp nhận chuẩn hóa CRLF→LF của Foundry.',
        '- RPC ban đầu thiếu trạng thái lịch sử; kiểm chứng và fork được chạy lại bằng PublicNode. Hai lần fork chưa hoàn tất được giữ riêng (lỗi thay file trên Windows và lỗi đọc trạng thái lịch sử).',
        '- Giao dịch cấp SIN đầu tiên đã thành công nhưng kiểm tra số dư bằng latest trả dữ liệu cũ. Lần cấp vốn v2 tái sử dụng receipt cũ, đọc block cụ thể và không gửi lại transfer đó.',
        '- Lượt local trước phục hồi handler đạt 365 test và hai invariant lỗi setup do artifact handler chỉ có ABI. Sau phục hồi từ artifact đã đối chiếu source, full suite đạt 367/367; log cũ vẫn được giữ.',
        '- Các lần dừng trên là lỗi công cụ/provider trước hoặc sau thao tác đã ghi nhận, không phải receipt revert của hợp đồng. Bằng chứng PASS cuối được tách khỏi lịch sử thử chưa hoàn tất.',
        '', '## Bằng chứng local','',
        '- [Deployment manifest](deployment-manifest.json)',
        '- [Giao dịch deployment](deployment-transactions.json)',
        '- [Bytecode, trạng thái và quyền](active-deployment-verification-v3.json)',
        '- [Kết quả giao dịch live](live-results.json)',
        '- [Cấp vốn đã đối chiếu](funding-results-v2.json)',
        '- [Fork rehearsal thành công — chỉ local](fork-rehearsal-v3.json)',
        '- [Snapshot cuối trên chain](final-readback.json)',
        '- [Đối chiếu bằng chứng độc lập](evidence-review.md)',
        '- [Nguồn đóng băng](source-bindings.json)',
        '- [Kiểm thử local](local-validation/summary.json)',
        '', 'Các file JSON giữ receipt, block hash, calldata, checks và checkpoints. Không chứa private key.']
    (HERE/'RESULTS_VI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'report':str(HERE/'RESULTS_VI.md'),'atoms':len(rows),'transactions':len(live['transactions']),'checks':len(live['checks']),'expectedReverts':len(negatives),'routes':dict(counts)}))

if __name__=='__main__': main()
