# Review và khắc phục 12 model CAEM

Ngày 08/10/2026. Phạm vi: generator `build_models.py`, 12 JSON models, domain catalog và model predicates; đối chiếu CAEM schema/domain references với source ATP 2.4. Không gửi giao dịch, đọc secrets hoặc sửa contracts.

**Ba finding P2 của review đầu đã được sửa trong generator và regenerate đủ 12 models.** 36 candidates vẫn BLOCKED; không thêm contract facts, address, mandate, amount hay time giả định. Kết quả kiểm tra tại [model-checks.json](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/model-checks.json).

## 1. Net payable, gross escrow và phí đã tách riêng

Finding đầu: exact claim payout/coupon/hoàn cọc/payroll có thể bị shortpay nếu adapter copy approved payable thành `grossValue`. Normal RELEASE trừ phí 1,5% SIN hoặc 2,5% supported stablecoin; dispute có rate khác. Khoản được duyệt 100 không tự đồng nghĩa recipient nhận 100 khi gross cũng là 100. [Fee rates](C:/Sinera/ATP/src/settlement/SettlementFeePolicy.sol:18), [payout calculation](C:/Sinera/ATP/src/settlement/SettlementEngine.sol:135).

Đã sửa `monetaryTerms` cho cả 36 candidates:

- `approvedNetPayable` và `escrowGrossValue` là record riêng, amount/token/base-units chưa xác định.
- `businessAmountBasis=UNKNOWN_NET_OR_GROSS`; fee bearer, allocation approval và rounding policy chưa xác định; `grossUpAuthorized=false`.
- `actualFeeQuotation.status=MISSING`, cần quotation đúng config/token/route, actual fee-policy hash, block/source và validity basis. Một quote normal route không bảo đảm payout của dispute route.
- Gate bắt buộc approve net/gross basis, bên chịu phí, bất kỳ gross-up, quote thực tế và expected net receipt sau rounding. Không tự tăng gross để đủ net.
- Outcome map riêng cho RELEASE/REFUND/CANCELLED/EXPIRED/SPLIT; legal debt discharge không được suy ra chỉ từ protocol finality.

Căn cứ sửa: [money_terms](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/build_models.py:189), [outcome semantics](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/build_models.py:212).

## 2. Logical roles và fact authorities đã phân tách

Finding đầu: một CERTIFIER và một EA cho toàn domain gộp registry/custody/eligibility hoặc procurement approval/receiving vào cùng node; câu chữ tách biệt trong tên không đủ cho validator.

Đã thay bằng **52 fact-authority requirements** riêng trên 12 domains; mỗi requirement có một fact scope, principalRef cụ thể, mandate/address/controller chưa xác định và không có granted capabilities. Ví dụ RWA có registry/title, custody, eligibility, record-date entitlement, coupon amount, redemption approval; framework có supplier qualification, procurement approval, quality acceptance, framework budget, recovery determination. Từng candidate chỉ tham chiếu các requirement dự kiến liên quan; scope chưa gán candidate được giữ ngoài danh sách bắt buộc và chờ source facts.

Mỗi model còn có logical refs riêng cho B/S commitment approver, B/S root-wallet signer, business acceptance của từng candidate, observer, AI planner, delegated executor, executor operator và transaction submitter. Commitment approval không tự thành quyền ký transaction; business acceptance không tự thành root signing authority; evidence submission không cấp quyền completion. Tất cả address/controller/mandate/assignment vẫn UNKNOWN/null, capability grant rỗng. Distinct role IDs không chứng minh các controller độc lập và không bắt buộc vai trò thuộc người khác nhau nếu policy chưa nói vậy. [Fact-role catalog](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/build_models.py:107), [per-candidate requirements](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/build_models.py:163).

## 3. B/S legal-person kind đã đổi về UNKNOWN

Finding đầu: hardcode BUSINESS không có căn cứ cho policyholder, investor, lessee hoặc worker. Hai principal B/S và các placeholder roles hiện dùng `type=UNKNOWN`; role nghiệp vụ không quyết định HUMAN/BUSINESS hoặc legal worker status. Identity/mandate phải được xác lập bằng source thích hợp trước materialization. [Principal factory](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/build_models.py:181).

## Cash direction và graph giữ nguyên ranh giới

| Case | `rootBuyer` / nguồn tiền | `rootSeller` / người nhận khi RELEASE | Ý nghĩa |
|---|---|---|---|
| D06-A2 insurance payout | Insurer S | Beneficiary mẫu B | Cash leg đã chốt sau authority; beneficiary khác policyholder cần principal riêng |
| D07-A2 coupon, A3 redemption | Issuer S | Investor B | Không chứng minh title/custody/DvP |
| D11-A2 hoàn cọc đã chốt | Lessor S | Lessee B | Khoản chi trả mới; không giả làm deposit custody tự refund |

Trong cả 36 model candidates hiện tại, topology đề xuất là **payer == rootBuyer**; sponsored payer/executor chưa được authorize. Vì thế trường businessMeaning dùng từ PAYER chỉ mô tả topology này. Quy tắc runtime tổng quát luôn là **REFUND/CANCELLED/EXPIRED về ROOT_BUYER**, không phải payer bất kỳ. Nếu bổ sung sponsor/delegate làm payer, phải giữ refund rootBuyer và sửa cash-role binding/outcome annotation tương ứng; không tái sử dụng câu PAYER như quy tắc protocol. [IntentValidator refund invariant](C:/Sinera/ATP/src/core/IntentValidator.sol:230).

Với payout/coupon/hoàn cọc ở bảng trên, protocol REFUND về nguồn S không phải khoản hoàn theo business semantics. RELEASE là nhánh chi trả creditor cần đối soát net; SPLIT là partial cash settlement cần quyết định và đối soát; refund/cancellation không tự xóa khoản nợ business. Pending cancellation/expiry được thêm vào gate phải chấp thuận. [Core cancellation](C:/Sinera/ATP/src/core/AtomCore.sol:326), [Core timeout](C:/Sinera/ATP/src/core/AtomCore.sol:456).

Chín relation endpoints vẫn là giả thuyết, có `relationAssumptions.status=PROPOSED_NOT_SOURCE_CONFIRMED` và `enforcedBeforeConfirmation=false`. Recovery A3→A1 chưa được dùng làm constraint đã xác nhận; target thực có thể khác. StandingIntent của B ghi rõ không authorize spending của S. Không có cycle trong các cạnh hiện tại và không giả định cross-Atom atomicity.

## Kết quả kiểm tra local

- 12 models pass Draft 2020-12 CAEM schema bằng registry schemas local; không chỉ kiểm JSON parse.
- 36/36 candidates còn BLOCKED, businessAuthorityGranted=false, authorityEffect=NONE.
- Kiểm ID/reference, logical actor separation, fact-scope→principal/evidence linkage, cash direction/refund, unknown TimePolicy/business clocks, net/gross/fee-quote unknown và debt-outcome boundary đều pass.
- 36/36 candidates bị `require_runtime_emission_authorization` từ chối do chưa materializable, còn blockers, address/mandate/time/amount/quote chưa đủ. Hàm chỉ là **precondition gate**, không phải compiler đủ chức năng; không tạo calldata hay transaction. Nếu sau này gate pass vẫn cần ABI/signature/runtime/quote freshness/balance validation riêng.
- Source inventory ban đầu giữ nguyên SHA256 `df9c378f86609e3a2fa9acc8b1e335004df54e8cc366e627d3a72c75920c316b`; rebuild ghi `source-current-inventory.json` khi có backup ZIP hoặc inventory cũ. Current source đang có thể được agent khác chỉnh; cần root rebuild/hash cuối sau khi tất cả chỉnh sửa xong.

Technical probes riêng chỉ dùng synthetic context/domain tag/model hash với runtime parameters mẫu. Chúng không biên dịch đủ 36 business candidates, không vượt các gate UNKNOWN và không chứng minh domain facts/authority đã được xác nhận. Generic live evidence tiếp tục mang scope `GENERIC_PRIMITIVE_ONLY_NOT_A_LIVE_DOMAIN_SCENARIO`.
