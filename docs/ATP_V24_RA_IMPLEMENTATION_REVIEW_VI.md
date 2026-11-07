# ATP v2.4 — R-A và award độc lập

Ngày: 18/09/2026. Phạm vi: bản triển khai local theo lựa chọn R-A của người dùng.
Kết quả kiểm thử và điều kiện triển khai do [release gates](ATP_RELEASE_SECURITY_GATES.md) quản lý.
Các kết quả 282 test của v2.3 là bằng chứng lịch sử; không dùng thay cho kiểm thử v2.4.

## Luồng dispute đã chốt

`Tn = openedAt + negotiationWindow`; `Tf = Tn + 14 ngày`.

| Khoảng thời gian | Giai đoạn | Đường giải quyết được phép |
|---|---|---|
| `now < Tn` | NEGOTIATION | Buyer+Seller; Sinera Approval+Buyer; Sinera Approval+Seller |
| `Tn <= now < Tf` | ARBITRATION / chuẩn bị hồ sơ | Buyer+Seller tự dàn xếp |
| `now >= Tf` | ARBITRATION / được thi hành award | Buyer+Seller hoặc award độc lập của hội đồng 2/3 |

Chỉ có hai giai đoạn live. Mốc Tf không tạo thêm giai đoạn, không tự chọn kết quả và không tự
chuyển tiền. Hai route Sinera+root đóng theo Tn, kể cả chưa có giao dịch `advanceCase`. Một award
hợp lệ gửi từ Tf (`now >= Tf`) tự ghi nhận chuyển sang ARBITRATION nếu cần; keeper gọi muộn không reset clock.

Mỗi root được ghi một filing hash. Case Authority có thể attest một filing đã ghi kèm proceeding
hash; thiếu filing hoặc attestation không ngăn award đủ điều kiện. Filing vẫn có thể được ghi trong
ARBITRATION sau Tf, trước finalization.

Buyer+Seller được tự dàn xếp cho đến khi có finalization thành công. Award đã ký ngoài chain
chưa giữ quyền ưu tiên. Finalization hợp lệ đầu tiên được thực thi on-chain có hiệu lực; mọi
award/consensus đến sau bị từ chối. Không có kháng nghị, sửa payout sau finality hoặc admin override.

## Authority và sự chấp thuận

`ArbitrationAwardAuthority` là contract riêng với đúng ba địa chỉ thành viên bất biến và threshold
hai. Proof phải chứa đúng hai thành viên khác nhau với chữ ký hợp lệ; một thành viên không thể
tính hai phiếu. Thành viên có thể là EOA hoặc ví ERC-1271. Contract không có admin, thay thành viên,
thực thi giao dịch tùy ý hoặc giữ escrow.

Authority profile ràng buộc bốn địa chỉ: Sinera Approval, Sinera Execution, Case Authority,
Award Authority; thêm `awardCommitteeHash` của danh sách ba thành viên có thứ tự và threshold 2.
Profile được ràng buộc trong config và resolution policy của Atom. Buyer chấp thuận qua intent
hoặc quyền delegation tương ứng; Seller chấp thuận qua chữ ký intent cho acceptance NONE hoặc
qua bước acceptance trước khi Atom ACTIVE. Không thể mở dispute/thi hành award cho escrow còn
PENDING mà Seller chưa chấp thuận.

Hai root không được trùng các authority hoặc thành viên committee. Config mới không thay đổi
authority của Atom đã tạo. Registry kiểm tra version, interface, backlink và các commitment;
những readback này không chứng minh code của module tùy ý là bất biến. Bảo đảm committee cố định
áp dụng cho contract tích hợp đã được kiểm tra, còn chính sách bên trong ví ERC-1271 thành viên
vẫn có thể thay đổi.

## Ký và thi hành award

Core cung cấp entry point:

```solidity
finalizeDisputeByAward(
    bytes32 atomId,
    ATPTypes.SettlementDecision decision,
    bytes32 evidenceHash,
    bytes32 contextHash,
    uint64 validUntil,
    bytes authorityProof
)
```

Quy trình client:

1. Kiểm tra Atom đang DISPUTED, đọc config đã snapshot, ACM tương ứng và `caseSummary(atomId)`;
   kiểm tra committee/profile đã chấp thuận. `hashAwardApproval` sẽ revert nếu case chưa được mở.
2. Chuẩn bị toàn bộ `SettlementDecision` gồm đúng bảy trường dưới đây. `resolutionId` khác zero
   làm mã award; evidence/context hash cũng phải khác zero. Kiểm tra decision bằng
   `Core.isValidResolutionDecision(atomId, decision)` trước khi yêu cầu ký.
3. Lấy decision hash và award digest từ đúng ACM theo API dưới đây. Digest EIP-712 ràng buộc
   chain, ACM, version 2.4.0, Core, Atom/config, case nonce/genesis, authority profile/set,
   resolution policy, toàn bộ decision, evidence/context và expiry. Ký typed-data `DisputeAward`
   với đúng domain và trường đã snapshot; không thêm prefix `personal_sign` vào digest đó.
4. Hai thành viên ký cùng digest; đóng gói proof theo ABI dưới đây. Thứ tự hai người ký không
   ảnh hưởng quorum; không chèn bytes dư hoặc encoding không canonical.
5. Khi `Tf <= block.timestamp < validUntil`, bất kỳ địa chỉ nào cũng có thể relay package qua
   Core. `validUntil` là Unix timestamp tính bằng giây, kiểu `uint64`; phải lớn hơn Tf để có
   khoảng thời gian thi hành. Relayer không cần là Sinera Execution và không được sửa người nhận,
   decision hay phí.

| Trường của `SettlementDecision` | Kiểu ABI | Yêu cầu |
|---|---|---|
| `outcome` | `uint8` (enum `ATPTypes.TerminalOutcome`) | RELEASE = 1, REFUND = 2 hoặc SPLIT = 3 |
| `sellerShareBps` | `uint16` | RELEASE: 10000; REFUND: 0; SPLIT: 1…9999 |
| `entitledToBuyer` | `uint256` | Số lượng tài sản ghi entitlement cho Buyer |
| `consumedForBuyer` | `uint256` | Số lượng tài sản ghi nhận consumed cho Buyer |
| `unlockedToSeller` | `uint256` | Số lượng tài sản mở khóa về Seller |
| `burned` | `uint256` | Số lượng tài sản ghi nhận burned |
| `resolutionId` | `bytes32` | Mã award khác zero, được ký cùng toàn bộ decision |

Tổng bốn phần tài sản phải bằng lượng đang khóa và từng phần khác zero phải tuân thủ minimum/step của
asset; Atom không có asset khóa thì cả bốn phần bằng zero. Các phần này dùng đơn vị tài sản,
không phải số tiền thanh toán hoặc tỷ lệ BPS.

```solidity
bytes32 decisionHash = acm.hashDecision(decision);
bytes32 digest = acm.hashAwardApproval(
    atomId, decisionHash, evidenceHash, contextHash, validUntil
);
```

Domain EIP-712 có `name = "ATP"`, `version = "2.4.0"`, `chainId` của chain triển khai và
`verifyingContract` là **địa chỉ ACM**. Core và Award Authority không phải verifying contract
của typed-data này. Kiểu message phải giữ đúng tên, thứ tự và kiểu trường:

```text
DisputeAward(address atomCore,bytes32 atomId,bytes32 configId,uint64 caseNonce,bytes32 caseGenesisHash,bytes32 decisionHash,bytes32 authorityProfileHash,bytes32 authoritySetHash,bytes32 resolutionPolicyHash,bytes32 evidenceHash,bytes32 contextHash,uint64 validUntil)
```

`atomCore` lấy từ `acm.atomCore()`; config, nonce, genesis, authority profile/set và resolution
policy lấy từ case đã snapshot. Client dựng typed-data cần đối chiếu digest tự tính với kết quả
`hashAwardApproval` trước khi ký.

```solidity
bytes memory authorityProof = abi.encode(
    IArbitrationCaseManager.SignerSignature(memberA, signatureA),
    IArbitrationCaseManager.SignerSignature(memberB, signatureB)
);
```

`SignerSignature` gồm `address signer` và `bytes signature`. Với thành viên ERC-1271, `signer`
phải là địa chỉ ví thành viên đã commit trong committee, không thay bằng địa chỉ owner của ví.
`signature` chứa proof theo quy tắc ví đó; Award Authority gọi ví để kiểm tra tại lúc thi hành.

Chữ ký hợp lệ chưa đủ nếu Atom không DISPUTED, chưa đến Tf, hết hạn, sai case/domain/authority,
decision không bảo toàn tài sản hoặc Atom đã final. Chỉ Core bất biến được consume award tại ACM.

## Thanh toán và phí

Award dùng route riêng `DISPUTE_ARBITRATION_AWARD` (ordinal 9), source `ARBITRATION_AWARD` (4).
Phí award là 15% trên toàn bộ escrow; Buyer+Seller vẫn là 5%. Không cộng phí ordinary vào dispute.
Tổng phí bằng floor(escrow × tỷ lệ); Seller chịu floor(Seller gross × tỷ lệ); Buyer chịu phần phí
còn lại. Tỷ lệ và fee wallet đã snapshot, trọng tài/relayer không truyền mức phí mới.

Core, ACM, Engine, Vault và AssetRegistry hoàn tất trong cùng giao dịch. Lỗi thanh toán bắt buộc
cho Buyer/Seller hoặc xử lý asset hoàn tác cả consumption, trace, finality và fee claims. Phí được
ghi thành nghĩa vụ riêng trong Vault rồi chuyển tới fee wallet qua `claimFee`; lỗi fee wallet chỉ
làm claim đó thất bại và có thể thử lại, không hoàn tác tiền principal đã trả.

Pause creation và thu hồi các settlement role cũ không chặn award của Atom đã tạo. Cần đủ hai
trọng tài hợp tác và token vẫn cho phép thanh toán; không có lời bảo đảm thoát tiền vô điều kiện.

## Receipt và metadata

`ReceiptData` giữ nguyên tuple 22 trường; route mới phân biệt award với các consensus routes.
`finalizedBy` ghi địa chỉ caller trực tiếp của entry point tại Core; trường này không xác định
ai đã ký phán quyết. Thành viên committee cũng có thể làm relayer. `CaseSummary` thêm award authority,
committee hash và proof hash. Event `AwardDecisionConsumed` và case trace ràng buộc bằng chứng
award với decision đã thi hành. Trường first/second signer của consensus bằng zero cho award;
chữ ký committee nằm trong proof riêng, không được diễn giải thành chữ ký Buyer/Seller.

Receipt hiển thị evidence hash, resolution/award ID, case nonce, trace commitment và relayer.
Builder offchain schema v2 ghép Core/events/ACM tại block hash cố định, kiểm tra route 9, committee,
Tf, proof commitment và phí 15%. Builder không tự thu thập hoặc xác minh lại raw chữ ký trọng tài;
nó đối chiếu bằng chứng đã được execution của Core/ACM chấp nhận.

Metadata registry vẫn là namespace của publisher, không có quyền của trọng tài và không nằm trong
settlement. Lỗi URI/resolver/publication không chặn award hoặc nhận tiền.

## Ranh giới phiên bản và kiểm chứng

Protocol/EIP-712 là `2.4.0`, config domain `ATP_CONFIG_ID_V2_4`, trace domain `ATP_CASE_TRACE_V2_4`.
Cần tạo stack và signature/config artifacts mới; không tái dùng escrow, case hoặc chữ ký của
deployment cũ. Script triển khai yêu cầu ba địa chỉ committee và fee wallet rõ ràng; không cấp
quyền settlement qua role có thể thu hồi. Chưa deploy hoặc broadcast.

Kiểm chứng mặc định cục bộ đã hoàn tất: **340 test Solidity duy nhất / 22 suite**
(328 unit, 10 fuzz, 2 invariant), toàn bộ 15 thư mục test.
Fuzz chạy 512 lần/test; invariant chạy 256 × depth 128, 32.768 calls/test và không có call revert.
Hai invariant kiểm tra bảo toàn inventory và số lock theo config của AssetRegistry; đây không phải
chứng minh invariant toàn bộ protocol hoặc mọi đường thoát tiền.
Có thêm **21 test Python** cho metadata builder; ABI-only typecheck **308 source**, không lỗi.
Hai peripheral harness chỉ được kiểm tra ABI, chưa chạy formal proof. Format, high-severity lint
và production size checks đều pass; Core runtime **24,480 bytes**, còn **96 bytes** headroom.
Lint có một false positive ở phép tạo bitmask trong helper Base64 của test và hai gợi ý mutability
cho helper ký test; đã ghi [đánh giá từng cảnh báo](../audit/results/v2.4-ra-2026-09-18-lint-review.json), không có cảnh báo lint high ở production.

[Manifest kiểm chứng](../audit/results/v2.4-ra-2026-09-18-verification.json) ghi lệnh, thời gian UTC, hash source/dependency/tool/log/artifact,
khử test trùng theo `(suite, test)` và đối chiếu metadata compiler với source hiện tại (raw hoặc LF).
Tất cả suite có artifact được chọn với compiler-source metadata đã đối chiếu. Việc đối chiếu này không phải tái lập compiler độc lập.
[Triage Slither](../audit/results/v2.4-ra-2026-09-18-slither-triage.json) phân loại đủ 66 findings:
32 false positive,
20 accepted design,
2 accepted legacy behavior,
12 informational; không còn mục chưa triage và chưa xác nhận
lỗ hổng khai thác được trong phạm vi review cục bộ.

Phạm vi, runtime từng module và các gate còn lại được ghi tại
[Release Gates §5.5](ATP_RELEASE_SECURITY_GATES.md#55-current-v24-r-a-implementation---18-september-2026).
Production vẫn bị chặn: chưa có audit độc lập cho frozen scope, formal recertification, chiến dịch
CI-strength, compiler reproduction độc lập hoặc deployment/readback mới. Kết quả formal/audit
của phiên bản cũ không chứng nhận bản này; local pass không bảo đảm thoát tiền vô điều kiện.
