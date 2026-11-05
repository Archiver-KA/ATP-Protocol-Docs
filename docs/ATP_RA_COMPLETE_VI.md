# R-A — Quy tắc dispute đầy đủ theo ATP v2.4

Ngày đối chiếu: 18/09/2026. Tài liệu này diễn giải hành vi của code v2.4 hiện có,
không bổ sung quyền hoặc thay đổi chính sách settlement. Chi tiết ABI/chữ ký nằm trong
[bản triển khai R-A](ATP_V24_RA_IMPLEMENTATION_REVIEW_VI.md); đặc tả chuẩn nằm trong
[Protocol Specification](ATP_PROTOCOL_SPECIFICATION.md).

## 1. Nội dung của R-A

**R-A giữ quyền Buyer và Seller cùng tự dàn xếp đến trước finality, đóng hai route
Sinera + một bên khi hết thương lượng, và cho phép hội đồng trọng tài đã được chấp thuận
trước thi hành award độc lập từ Tn + 14 ngày, với quorum 2/3 và phí 15%.**

R-A/R-B là lựa chọn về các route đồng thuận còn mở ở giai đoạn cuối. Cả hai phương án
đều có thể đi cùng award độc lập. R-B giữ cả ba route đồng thuận ở bước cuối; code
v2.4 đang áp dụng R-A.

## 2. Điều kiện mở dispute và hai giai đoạn

Với policy `EITHER_ROOT`, đúng Buyer hoặc Seller gốc được mở dispute khi Atom đang
`ACTIVE`, trong khoảng `executionDeadline <= now < challengeDeadline`. Mở thành công
đưa Atom sang `DISPUTED` và mở case `NEGOTIATION` trong cùng giao dịch. Một bên khác
không thể mở lại case để đổi người mở hoặc đặt lại đồng hồ.

```text
T0 = openedAt
Tn = T0 + negotiationWindow của policy đã được chấp thuận
Tf = Tn + 14 ngày
```

Chỉ có hai giai đoạn xử lý: **NEGOTIATION → ARBITRATION**. `NONE` là trước khi mở
case; `CONSUMED` là sau khi quyết định đã được sử dụng để finalize, không phải giai
đoạn xử lý thứ ba.

| Khoảng thời gian khi Atom còn DISPUTED | Ý nghĩa | Route được phép |
|---|---|---|
| `T0 <= now < Tn` | NEGOTIATION: thương lượng | Buyer+Seller; Sinera Approval+Buyer; Sinera Approval+Seller |
| `Tn <= now < Tf` | ARBITRATION: chuẩn bị hồ sơ | Buyer+Seller |
| `now >= Tf` | ARBITRATION: đủ điều kiện thời gian để thi hành award | Buyer+Seller hoặc award 2/3 |

Ví dụ `negotiationWindow = 7 ngày`: bước cuối có thể được ghi nhận từ ngày 7;
award được thi hành sớm nhất từ ngày 21, tính từ lúc mở dispute. Số 7 chỉ minh họa,
không phải giá trị mặc định được đặt lại bởi R-A.

Thời gian trôi qua không tự gửi transaction hoặc sửa storage. Bất kỳ ai cũng có thể
gọi `advanceCase` từ Tn. Hai route Sinera+root vẫn đóng đúng Tn kể cả chưa ai gọi
chuyển bước. Một award hợp lệ từ Tf tự chuyển case còn lưu `NEGOTIATION` sang
`ARBITRATION` rồi consume trong cùng transaction. Chuyển bước muộn không đổi Tn/Tf.

**14 ngày là khoảng chờ tối thiểu trước khi thi hành award**, không phải hạn buộc
trọng tài đã phán quyết. Đến Tf không tự refund, release hoặc split tiền.

## 3. Route, chữ ký, người gửi và phí

| Route | Phê duyệt bắt buộc | Người gửi transaction vào Core | Thời gian hợp lệ | Phí trên toàn escrow |
|---|---|---|---|---|
| Buyer+Seller | Chữ ký của cả hai root | Bất kỳ relayer | Cả hai giai đoạn, trước finality | 5% |
| Sinera+Buyer | Sinera Approval và Buyer | Đúng Sinera Execution Authority | Chỉ `now < Tn` | 15% |
| Sinera+Seller | Sinera Approval và Seller | Đúng Sinera Execution Authority | Chỉ `now < Tn` | 15% |
| Award độc lập | Hai thành viên khác nhau trong committee ba người | Bất kỳ relayer | `Tf <= now < validUntil`, trước finality | 15% |

Các package consensus cũng phải còn hạn chữ ký. Package Sinera+root được ký trước
Tn nhưng gửi từ Tn trở đi vẫn bị từ chối. Sinera Execution là ràng buộc người gửi
cho hai mixed routes; địa chỉ này không tự được tính thêm một phiếu.

## 4. Authority đã được chấp thuận trước

`ArbitrationAwardAuthority` tích hợp là contract riêng, gồm ba địa chỉ thành viên
khác nhau, khác zero và bất biến; threshold cố định là hai. Contract không có admin,
cơ chế thay thành viên, quyền rút escrow hoặc quyền thực thi giao dịch tùy ý.

Authority profile ràng buộc Sinera Approval, Sinera Execution, Case Authority,
Award Authority và `awardCommitteeHash` của danh sách thành viên cùng threshold.
Profile/policy được ràng buộc với config của Atom mà các bên chấp thuận. Buyer
chấp thuận qua intent hoặc delegation hợp lệ; Seller chấp thuận theo intent hoặc
luồng acceptance của preset trước khi Atom ACTIVE. Không thể dùng award cho Atom
còn PENDING chưa có sự chấp thuận cần thiết của Seller.

Buyer/Seller gốc không được trùng các authority hoặc thành viên committee.
Kích hoạt config mới không thay committee cho Atom đã tạo. Case Authority chỉ
xác nhận hồ sơ thủ tục; vai trò này không tự có quyền phân chia escrow.

Thành viên committee có thể là EOA hoặc ví ERC-1271. Địa chỉ thành viên cố định
không làm chính sách owner/module bên trong ví ERC-1271 trở thành bất biến; chữ ký
của ví được kiểm tra theo chính sách tại thời điểm thi hành.

## 5. Hồ sơ và attestation

Khi storage đã ở `ARBITRATION`, mỗi root được ghi đúng một `filingHash` khác zero.
Hash đó không được ghi đè. Case Authority có thể attest một filing đã có thật kèm
`proceedingHash` khác zero, một lần cho case.

Thiếu filing của một hoặc cả hai bên, thiếu attestation hoặc chưa có transaction
chuyển bước riêng không được ngăn award hợp lệ từ Tf. Filing muộn vẫn được ghi
trước finality, không reset thời gian. Code không đặt thời hạn nộp filing tại Tf
và không xác nhận tính đúng đắn của nội dung bằng chứng offchain.

## 6. Phạm vi phán quyết và điều kiện thi hành

Award chọn một kết quả: `RELEASE`, `REFUND` hoặc `SPLIT`. `sellerShareBps` lần lượt
là 10000, 0 hoặc 1…9999. Cùng với kết quả tiền, award phải ký bốn phần phân bổ asset:
`entitledToBuyer`, `consumedForBuyer`, `unlockedToSeller`, `burned`.

Tổng bốn phần phải bằng lượng asset đang khóa; từng phần khác zero phải tuân thủ
minimum/step của asset. Không có asset khóa thì bốn phần bằng zero. Tỷ lệ tiền và
số lượng asset là những trường riêng trong decision; chữ ký phải ràng buộc tất cả.

Trọng tài và relayer không được thay token, tổng escrow, recipient, treasury hoặc
tỷ lệ phí. Seller nhận tiền tại root Seller đã ràng buộc; phần Buyer được trả về
`refundBeneficiary` đã ghi trong escrow và bắt buộc bằng root Buyer, kể cả trong
luồng delegation.

Một package award có hiệu lực thi hành khi đồng thời đáp ứng:

1. Atom đang `DISPUTED`, case còn live và chưa có finalization thành công.
2. `Tf <= block.timestamp < validUntil`.
3. Decision hợp lệ; `resolutionId`, `evidenceHash`, `contextHash` đều khác zero.
4. Đúng hai thành viên committee khác nhau ký cùng nội dung; proof có encoding canonical.
5. Chữ ký đúng chain/domain/version, ACM, Core, Atom/config, case nonce/genesis,
   authority profile/set, resolution policy, decision, evidence/context và expiry.
6. Các bước settlement bắt buộc về tiền và asset đều thực hiện thành công.

Domain EIP-712 của `DisputeAward` dùng `name = ATP`, `version = 2.4.0`, chainId hiện
tại và `verifyingContract = ACM`. Client lấy `hashDecision` và `hashAwardApproval`
từ đúng ACM; không dùng Core hoặc Award Authority thay địa chỉ verifying contract.
Quy trình ký và ABI proof đầy đủ được ghi tại
[Ký và thi hành award](ATP_V24_RA_IMPLEMENTATION_REVIEW_VI.md#ký-và-thi-hành-award).

Sau khi đủ chữ ký, bất kỳ ai cũng có thể gửi package tới
`AtomCore.finalizeDisputeByAward(...)`. Người gửi không cần thêm chữ ký Buyer/Seller
hoặc một lần cho phép của Sinera Execution. Chỉ Core đã ràng buộc được consume
award tại ACM; gọi trực tiếp ACM từ tài khoản ngoài không thay thế entry point này.

## 7. Finality và quyền tự dàn xếp

Buyer+Seller được tiếp tục tự dàn xếp, kể cả sau Tf hoặc sau khi trọng tài đã ký
award ngoài chain, miễn chưa có finalization thành công.

**Finalization hợp lệ đầu tiên được thi hành thành công onchain có hiệu lực.**
Các consensus/award đến sau bị từ chối. Chữ ký hoặc việc công bố hash award ngoài
chain không giữ chỗ hay tạo ưu tiên. Transaction bị revert không thắng cuộc đua này.

R-A hiện không có kháng nghị, lệnh tạm dừng thi hành award, quyền admin sửa payout,
hoặc thay phán quyết sau finality. Hai package award khác nhau cùng hợp lệ cũng
chịu quy tắc first-finality này.

## 8. Công thức phí và ví nhận phí

Gọi `V` là toàn bộ escrow, `s` là `sellerShareBps`, `r` là tỷ lệ phí theo BPS
(500 cho Buyer+Seller; 1500 cho mixed routes và award):

```text
SellerGross = floor(V × s / 10000)
BuyerGross  = V − SellerGross
TotalFee    = floor(V × r / 10000)
SellerFee   = floor(SellerGross × r / 10000)
BuyerFee    = TotalFee − SellerFee
SellerNet   = SellerGross − SellerFee
BuyerNet    = BuyerGross − BuyerFee

SellerNet + BuyerNet + TotalFee = V
```

Buyer chịu phần dư làm tròn của phí, tối đa thêm một đơn vị nhỏ nhất so với làm
tròn xuống riêng phần phí Buyer. Dispute không cộng thêm ordinary fee.
Ngay cả `REFUND` toàn phần trong dispute vẫn chịu phí 5% hoặc 15% theo route.

Ví dụ escrow 1.000 token, award cho Seller 60%: tổng phí 150; Seller gross 600,
phí Seller 90, Seller nhận 510; Buyer gross 400, phí Buyer 60, Buyer nhận 340.
Nếu Buyer+Seller tự dàn xếp cùng tỷ lệ, tổng phí 50; Seller nhận 570, Buyer nhận 380.

Phí 5% và 15% đều là khoản riêng dành cho `disputeFeeTreasury` đã snapshot.
Khi finalize, tiền phí còn được giữ và hạch toán tại Vault thành fee claim;
`claimFee` mới chuyển khoản đó tới fee wallet cố định. Bất kỳ ai có thể gọi claim
nhưng không đổi được người nhận. Claim thất bại không hoàn tác principal đã trả;
nghĩa vụ phí vẫn được hạch toán và có thể thử lại.

## 9. Tính nguyên tử và giới hạn thoát tiền

Core finality, case consumption, case trace, settlement tiền/asset và việc tạo fee
claims phải cùng commit hoặc cùng rollback. Nếu payout bắt buộc cho Buyer/Seller
hoặc xử lý asset thất bại, case không bị đánh dấu đã giải quyết thành công.

Việc pause tạo Atom mới hoặc thu hồi các settlement role cũ không tự khóa quyền
settle của Atom đã tạo trong các module tích hợp. Metadata/receipt/resolver không
là điều kiện bắt buộc của settlement.

ARBITRATION không có terminal timeout. Nếu không có Buyer+Seller consensus và
không đủ quorum hoạt động thì tiền có thể tiếp tục chờ ở bước cuối theo thiết kế.
Token bị pause/blacklist hoặc không cho phép payout bắt buộc cũng có thể chặn việc
thi hành. R-A không bảo đảm thoát tiền vô điều kiện hoặc tính công bằng của quyết
định do hai thành viên committee cùng chấp thuận.

## 10. Receipt, metadata và tình trạng triển khai

Award sử dụng route `DISPUTE_ARBITRATION_AWARD` (9), source `ARBITRATION_AWARD` (4).
Core/events/ACM cung cấp liên kết tới award ID, decision, evidence/context,
committee, proof hash và trace. `finalizedBy` là caller gửi transaction vào Core,
không phải danh tính của hai trọng tài. Receipt không chứa toàn bộ hồ sơ offchain.

Truy xuất dùng khóa `chainId + Core + atomId`; giữ `objectRef` ổn định và nối lịch
sử bằng `parentAtomKeys`. Metadata URI/digest/schema, publisher và revision thuộc
lớp metadata riêng. Dữ liệu publisher khai báo phải được phân biệt với trạng thái
và kết quả ATP đã kiểm tra. Lỗi resolver không ngăn nhận tiền.

Code R-A hiện có tại:

- [ArbitrationCaseManager](../src/resolution/ArbitrationCaseManager.sol): mốc thời gian, route, hồ sơ và consume.
- [ArbitrationAwardAuthority](../src/resolution/ArbitrationAwardAuthority.sol): committee 2/3 và kiểm tra proof.
- [AtomCore](../src/core/AtomCore.sol): entry point award, finality và điều phối settlement.
- [SettlementEngine](../src/settlement/SettlementEngine.sol): phân bổ tiền/asset và chọn phí theo route.
- [EscrowVault](../src/settlement/EscrowVault.sol): custody, payout và fee claims.

Bộ bằng chứng local v2.4 đã ghi nhận 340 test Solidity duy nhất và 21 test Python.
Lần đối chiếu tài liệu này xác nhận source/artifact vẫn khớp manifest hiện có;
không phải một lần chạy lại test hoặc formal proof. Xem
[manifest kiểm chứng](../audit/results/v2.4-ra-2026-09-18-verification.json) và
[Release Gates](ATP_RELEASE_SECURITY_GATES.md) để biết phạm vi và việc còn thiếu.
Code local chưa đồng nghĩa với đã deploy hoặc đã hoàn tất audit/formal độc lập.
