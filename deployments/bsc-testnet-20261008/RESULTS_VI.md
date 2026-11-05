# ATP v2.4 — BSC Testnet, 08/10/2026

**Kết quả: deploy mới và kiểm thử giao dịch đạt trong phạm vi bên dưới. Core mới luôn bật tạo Atom; không gửi lệnh pause/unpause.**

- Chain ID: **97**. Core: [0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c](https://testnet.bscscan.com/address/0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c).
- Config ID: `0x7abc539244cf4517dc09c0ea4bb3458eddecf79a2c37249e740da03f3d5b36bd`.
- Deploy: **44 giao dịch**, 16 module, block 135492193–135492730; receipt thành công, đã finalized.
- Test live: **142 giao dịch**, **28 Atom**, **600 kiểm tra**, **43 trường hợp từ chối qua eth_call**.
- Giao dịch mong đợi lỗi được kiểm tra bằng eth_call; không tính là giao dịch lỗi đã gửi lên chain.
- Kết thúc trên deployment/config mới: không còn Atom/escrow/fee claim/asset lock đang hoạt động; số dư và nghĩa vụ Vault được đối chiếu.

## Chi phí testnet

| Hạng mục | tBNB gas |
|---|---:|
| Deploy | 0.0030881634 |
| Cấp token thử | 0.0000102618 |
| Kiểm thử live | 0.0050039511 |
| **Tổng** | **0.0081023763** |

## Kiểm thử local

- **367/367 test Solidity**, 23 suites, 0 fail, 0 skip; gồm seller delegation 27/27, AwardAuthority 19/19 và CaseManager 37/37.
- Hai invariant: mỗi test 256 runs × depth 128 = 32.768 calls, 0 revert; soak 2/2.
- **140/140 test Python** (21 metadata + 119 deployment tooling); `forge fmt --check` đạt.
- Test chạy bằng cached bytecode đã đối chiếu toàn bộ source trong compiler metadata và cấu hình solc 0.8.24/optimizer 500/viaIR/Cancun. Cache ABI-only được phục hồi có backup; lần compile mới dư thừa được dừng sau khi full suite đạt. Không tuyên bố full test bytecode đã được build mới trong lượt này.

## Phạm vi đã thử

- SIN, USDT, USDC: ký/nhận điều khoản, escrow, hoàn tất, phí và claim phí.
- Hủy pending bởi buyer/seller; sửa điều khoản, chấp nhận lại, hủy và hết hạn.
- Timeout pending/active, TIMEOUT_ONLY, batch có phần tử không hợp lệ.
- Tranh chấp: buyer–seller, Sinera–buyer, Sinera–seller; mỗi route gồm RELEASE, REFUND, SPLIT.
- Tài sản: entitlement, consumption, unlock, burn và bảo toàn số lượng.
- Delegation buyer/seller, thu hồi session, SessionExecutor clone/payer/refund/sweep và allowance về 0.
- SIN permit: nonce, replay, expiry; receipt soulbound; metadata revision.
- Trọng tài: mở tranh chấp, chuyển pha, filing buyer/seller, attestation, chặn award sớm, sau đó refund bằng đồng thuận.

**Giới hạn:** award thành công trên BSC chưa được chạy vì hợp đồng buộc chờ 14 ngày sau thời hạn đàm phán. Các nhánh award và nhiều điều kiện biên khác được kiểm tra local. Các kiểm tra này không phải khẳng định audit bảo mật hay sẵn sàng mainnet.

## Kiểm chứng deployment

- So sánh đầy đủ runtime của 16 module, gồm immutable và metadata compiler, với source snapshot.
- Kiểm tra trạng thái ban đầu, cấu hình, token, treasury và module backlinks tại block deployment đã finalized.
- Tái dựng lịch sử quyền của 6 module AccessControl và xác nhận deployer đã bỏ quyền.
- 573 kiểm tra trạng thái/quyền đạt. Snapshot cuối tại block finalized 135496719 đạt thêm 16 kiểm tra, gồm số dư thực tế SIN/USDT/USDC trong Vault đều bằng 0.
- External token và ba authority wallet được tái sử dụng sau khi kiểm tra runtime/owner. Ba authority wallet cùng một owner; đây là cấu hình test, không phải ba bên độc lập.

## Ma trận Atom live

| Tình huống | Route | Tạo | Kết thúc |
|---|---:|---|---|
| SIN normal acceptance | 1 | [tx](https://testnet.bscscan.com/tx/0xde7803ad65934310dfe36d3c895d24fa02eabef43fc7952fe5e8cb867d583750) | [tx](https://testnet.bscscan.com/tx/0xcc1e58db4860cfc5c0760e3dab88393c3364fe7df2f049de9ca7768665c32e4c) |
| USDT normal acceptance | 1 | [tx](https://testnet.bscscan.com/tx/0x741fa7750b31a86154d245392d680375dcfc017245bcfd2cac7eb6877571ad58) | [tx](https://testnet.bscscan.com/tx/0xa346d1339fd51ca3e61ff3b10fa4b177b66a46d070786baaf29f56d9f358eaf7) |
| USDC normal acceptance | 1 | [tx](https://testnet.bscscan.com/tx/0x827a4991bc071724041ff3213b88f9aaec3547d2b1bbaa403bfed848446ad735) | [tx](https://testnet.bscscan.com/tx/0xd84bce209a566b7de2dfe682e6cd12266e3ae424cf0566144d6e95044a915699) |
| pending cancellation by buyer | 4 | [tx](https://testnet.bscscan.com/tx/0x8ad532a62f6dc19f9289ee06f57ab825cb3ecff1f5dece137e9555bab0ea4b76) | [tx](https://testnet.bscscan.com/tx/0x2041509dd4e77b813556ef548e94d850c17e1034975ff04be4e2d8d29e151866) |
| pending cancellation by seller | 4 | [tx](https://testnet.bscscan.com/tx/0xf2580bbb811923fce4cd686c5e19c872f1eade0a04295121097f899556e0bb45) | [tx](https://testnet.bscscan.com/tx/0x9a1e8c35cd3425a50fce081b12ea476bfb266f7a7bc246bab3af118619c86f47) |
| revision accepted | 1 | [tx](https://testnet.bscscan.com/tx/0xf4a1b148a14be32dfcd566e9c5dcfeae95da9204ada80fb4bddbd2347c9de341) | [tx](https://testnet.bscscan.com/tx/0xdbcea42b423cba2c9212d140edd4b65bc5502cc24edb51d4ea869f06cf02a513) |
| revision cancelled | 4 | [tx](https://testnet.bscscan.com/tx/0x4a172d77888b6f6ccbbdea59161f016549e2541a09036412766458d281e7be81) | [tx](https://testnet.bscscan.com/tx/0x1e20c7454cd0e39cf5f5fce86bacebef9c5fb7fd04820494ac7eae8017bbbb99) |
| pending acceptance timeout | 5 | [tx](https://testnet.bscscan.com/tx/0x6c29ce0bd56f9f1c5a2c606d5272a5cc21b15570b89d7967807f29cb7038019f) | [tx](https://testnet.bscscan.com/tx/0x5ecfcaf65de729c663a179c7950ee46e5706b7539de4e5d7a15da58aa57b4c9b) |
| pending revision timeout | 5 | [tx](https://testnet.bscscan.com/tx/0x3fc22550644865a81407304b8e1373bfd2f588b62b862ec6c42a4502333f0bd1) | [tx](https://testnet.bscscan.com/tx/0xa7f966c5835e7ab97d4f37a3063b50b180dfa3126ec1e68c49d517167bead99f) |
| active TIMEOUT_ONLY batch | 3 | [tx](https://testnet.bscscan.com/tx/0x62a18ce51ebbee44603dd19289a7fc1e062347daf4d612173b236f79d60db794) | [tx](https://testnet.bscscan.com/tx/0xb23ae2f4d3d74f172a0eeac0ce9009e0667b5654a891e8567261b380a264a202) |
| asset disposition 1 | 1 | [tx](https://testnet.bscscan.com/tx/0xd0cd34b7b46db6670eefdfacf7bafab06057e9257c4c0fc17ed9af836c6af0f2) | [tx](https://testnet.bscscan.com/tx/0x5f289a440faf7016a90252aea32234d68f3c000d36720e247193259f94c75544) |
| asset disposition 2 | 1 | [tx](https://testnet.bscscan.com/tx/0x6a203c5cc6394f0678c717a141d8764b86d734573e43d1ce87ce1c8a71ead954) | [tx](https://testnet.bscscan.com/tx/0x9422dd1a51ee57ebfcb996ea95c5592cd299150dca5c9ea287c6130fc9eac4f3) |
| asset disposition 3 | 1 | [tx](https://testnet.bscscan.com/tx/0x2405e36827775c3bd7b227865a7e917973312df37b40e703e67f8629899bcffe) | [tx](https://testnet.bscscan.com/tx/0x74301166df2bff98d4957144f8a772a790f4978b775f21371e366083bf1b8d04) |
| asset disposition 4 | 1 | [tx](https://testnet.bscscan.com/tx/0x0f8115a4ce4a79fb6a8aaff664be5ea338afb46981d3139420fd55d3a96937e0) | [tx](https://testnet.bscscan.com/tx/0xf208742059ea83306bd2216d8a9c61cc080cb2b63c9d4e8b62f3fbe4f9064119) |
| consensus route 1 outcome 1 | 6 | [tx](https://testnet.bscscan.com/tx/0x52f5c209d809b951bcb2833eb192bf0c62de4e36944f1eeb8fd19b4223ee0ae8) | [tx](https://testnet.bscscan.com/tx/0xa88f0af5e0d1fdb5f27ceadc4bb0ef7678dcbbaa1e956c34c881666bfb8efe7d) |
| consensus route 1 outcome 2 | 6 | [tx](https://testnet.bscscan.com/tx/0x9cbf30725e8f39a07f38d8bb2e1003eaa4c8d860d19f0ae6c066e88d18b4c2db) | [tx](https://testnet.bscscan.com/tx/0x83b3cbe3cce9f55470fcbe719cfd1e8a5341b5bddf9ade60680f2070b8cd4f26) |
| consensus route 1 outcome 3 | 6 | [tx](https://testnet.bscscan.com/tx/0x78e37dac0134ea5148b98eee8a7a4589568da371e69d941895971b8a57cba8fa) | [tx](https://testnet.bscscan.com/tx/0x053f3f8cf70799f26c500b7a3d5542d631a8533054e0cc53aa6650869e723130) |
| consensus route 2 outcome 1 | 7 | [tx](https://testnet.bscscan.com/tx/0xf86b141c7258d11e1254f6c1cf84d3b26d707127a799afaab3f53eba56127d9a) | [tx](https://testnet.bscscan.com/tx/0x7834732489a9b5e7f82b9a493be8a2cdd7f4a40663148796139f98772f4c8d9f) |
| consensus route 2 outcome 2 | 7 | [tx](https://testnet.bscscan.com/tx/0xf258346745a84db48c887bf3a143e07c191e433930960814b5c5faf42ecaa708) | [tx](https://testnet.bscscan.com/tx/0x702da45d9dbf088277eb099095588bc3b61b51cc602954e65f6e9dc978d059c9) |
| consensus route 2 outcome 3 | 7 | [tx](https://testnet.bscscan.com/tx/0x918c4b369e998598875be002732b65cf6aa1d157dfe488ce0a4dbd58d3af3b31) | [tx](https://testnet.bscscan.com/tx/0x4cc5a9ead4e523349fc3d144147d4f6072b6f65c520cc762a315d85355baf00c) |
| consensus route 3 outcome 1 | 8 | [tx](https://testnet.bscscan.com/tx/0xe1af35147b5719ae5760e1f45bf095b3479d14c07bee51b3977863fe2ea27bf5) | [tx](https://testnet.bscscan.com/tx/0xef583f306edffa6b6e67f29907ada8f96433e8d9dcfd8dd78709da8fdcb5c8b2) |
| consensus route 3 outcome 2 | 8 | [tx](https://testnet.bscscan.com/tx/0x00cb52979365f8844dc8683a38e9aa1d32b1a1b226c55f1d859943d0ab7bacfc) | [tx](https://testnet.bscscan.com/tx/0x51eda7869d858148f5614805e6ff5cd012dafd468a1e1aee7788e5621bd91770) |
| consensus route 3 outcome 3 | 8 | [tx](https://testnet.bscscan.com/tx/0x6fbf7d67e89212c079056f32ce9af944fd9ad0c4b7080d4ec034abae0748b121) | [tx](https://testnet.bscscan.com/tx/0x27be2753eab19648fc9f83d127fc947225ba73dd204e6d69b62cad25852317fb) |
| arbitration advance filing and bilateral refund | 6 | [tx](https://testnet.bscscan.com/tx/0x46777e886f59a317628fee5e74bee52a8246e3f948d4bad48461392b4a84deeb) | [tx](https://testnet.bscscan.com/tx/0xd809d3f2912ecadf911072f7755ea575b78ec9bbdc056def0afde9b9ffc450dd) |
| delegated seller acceptance and buyer completion | 2 | [tx](https://testnet.bscscan.com/tx/0xe3ef303688d84cdfe8ee759b892be3f02018f539d00bbdbdcb55254f824f18d0) | [tx](https://testnet.bscscan.com/tx/0x0a0c961549f166928c44c58f58211088cd9e39b1193e49d44ad3ef0f6d89cd78) |
| delegated seller revision and buyer reacceptance | 2 | [tx](https://testnet.bscscan.com/tx/0xb76d1160de10642cea95f9ee6a3452c20c6d42413c4748b84ae90a9b575836cd) | [tx](https://testnet.bscscan.com/tx/0x3ce8e35138a09fa79de96057ff65fcfd791f552f6c24c2186ab2c9d434c96f0b) |
| revoked delegate fallback to root | 1 | [tx](https://testnet.bscscan.com/tx/0x769622f4201cd31ad4f3ac29415fd4679315a3be9e5217d9094b95e3751b69fc) | [tx](https://testnet.bscscan.com/tx/0xf37ec36d3205ab06d96e9502f1d179cb395ac3529c792a3c52482377c17fa66e) |
| SessionExecutor payer cancellation and capital sweep | 4 | [tx](https://testnet.bscscan.com/tx/0xb97502c0c5a6d56c234d0be820e459ee2d23ad35e94e004cf6fab9b6b158b5db) | [tx](https://testnet.bscscan.com/tx/0x0c98735fc230b2aa5b2a80d654fd17a98644050a282c5b80610d3779a497075d) |

## Địa chỉ mới

| Module | Địa chỉ BSC Testnet |
|---|---|
| SIN | [0x0cfc12f72acf42433949159700e08e20b8937712](https://testnet.bscscan.com/address/0x0cfc12f72acf42433949159700e08e20b8937712) |
| IntentValidator | [0xf93fd14b260e240e01d3aadb2b8ac2541619ee9b](https://testnet.bscscan.com/address/0xf93fd14b260e240e01d3aadb2b8ac2541619ee9b) |
| ProtocolConfigRegistry | [0xe13eb0ab51da756a3595644b3b8ba9620131a181](https://testnet.bscscan.com/address/0xe13eb0ab51da756a3595644b3b8ba9620131a181) |
| AtomCore | [0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c](https://testnet.bscscan.com/address/0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c) |
| EscrowVault | [0x0edeeb286d338dea2a8315f7de7aba096e59649b](https://testnet.bscscan.com/address/0x0edeeb286d338dea2a8315f7de7aba096e59649b) |
| SettlementFeePolicy | [0x8f75695794d47cb9c53b0494bb6038bfd534531a](https://testnet.bscscan.com/address/0x8f75695794d47cb9c53b0494bb6038bfd534531a) |
| AssetRegistry | [0x321176242797a9a07b5c317bdbba647d3e3be514](https://testnet.bscscan.com/address/0x321176242797a9a07b5c317bdbba647d3e3be514) |
| DelegationManager | [0x1624463de4727d91d027fcc16c6b3d932cbd38d5](https://testnet.bscscan.com/address/0x1624463de4727d91d027fcc16c6b3d932cbd38d5) |
| ArbitrationAwardAuthority | [0x60a5c7cfcf5a09a36e8311fbd36246d2cfe7c959](https://testnet.bscscan.com/address/0x60a5c7cfcf5a09a36e8311fbd36246d2cfe7c959) |
| ArbitrationCaseManager | [0xd507edd7a0cde5f6980afadba1798c57e2093b2b](https://testnet.bscscan.com/address/0xd507edd7a0cde5f6980afadba1798c57e2093b2b) |
| SettlementEngine | [0x47bd36ed2d09ad945faafc4b6cca7cfaba125e33](https://testnet.bscscan.com/address/0x47bd36ed2d09ad945faafc4b6cca7cfaba125e33) |
| TimeExecutor | [0xef3903f44b40a5253454bc0339a3ab13efe43cd2](https://testnet.bscscan.com/address/0xef3903f44b40a5253454bc0339a3ab13efe43cd2) |
| ATPMetadataRegistry | [0x750308185dc93f3d0e2892dc592f7659e96b5abe](https://testnet.bscscan.com/address/0x750308185dc93f3d0e2892dc592f7659e96b5abe) |
| ATPReceipt | [0xba7dd2eb89c47a686e8c6c8f0f5125351d5036f8](https://testnet.bscscan.com/address/0xba7dd2eb89c47a686e8c6c8f0f5125351d5036f8) |
| SessionExecutorFactory | [0x1721b784acdd2f1f691ec032dca3b86a030b2294](https://testnet.bscscan.com/address/0x1721b784acdd2f1f691ec032dca3b86a030b2294) |
| SessionExecutor | [0x69b041b5a261886b0eaf112dbd3bc8dff3180fdc](https://testnet.bscscan.com/address/0x69b041b5a261886b0eaf112dbd3bc8dff3180fdc) |

## Các lần chạy công cụ được giữ lại

- Bản kiểm chứng đầu tiên dừng ở khác biệt CRLF/LF; bản sửa đối chiếu exact compiler input và chỉ chấp nhận chuẩn hóa CRLF→LF của Foundry.
- RPC ban đầu thiếu trạng thái lịch sử; kiểm chứng và fork được chạy lại bằng PublicNode. Hai lần fork chưa hoàn tất được giữ riêng (lỗi thay file trên Windows và lỗi đọc trạng thái lịch sử).
- Giao dịch cấp SIN đầu tiên đã thành công nhưng kiểm tra số dư bằng latest trả dữ liệu cũ. Lần cấp vốn v2 tái sử dụng receipt cũ, đọc block cụ thể và không gửi lại transfer đó.
- Lượt local trước phục hồi handler đạt 365 test và hai invariant lỗi setup do artifact handler chỉ có ABI. Sau phục hồi từ artifact đã đối chiếu source, full suite đạt 367/367; log cũ vẫn được giữ.
- Các lần dừng trên là lỗi công cụ/provider trước hoặc sau thao tác đã ghi nhận, không phải receipt revert của hợp đồng. Bằng chứng PASS cuối được tách khỏi lịch sử thử chưa hoàn tất.

## Bằng chứng local

- [Deployment manifest](deployment-manifest.json)
- [Giao dịch deployment](deployment-transactions.json)
- [Bytecode, trạng thái và quyền](active-deployment-verification-v3.json)
- [Kết quả giao dịch live](live-results.json)
- [Cấp vốn đã đối chiếu](funding-results-v2.json)
- [Fork rehearsal thành công — chỉ local](fork-rehearsal-v3.json)
- [Snapshot cuối trên chain](final-readback.json)
- [Đối chiếu bằng chứng độc lập](evidence-review.md)
- [Nguồn đóng băng](source-bindings.json)
- [Kiểm thử local](local-validation/summary.json)

Các file JSON giữ receipt, block hash, calldata, checks và checkpoints. Không chứa private key.
