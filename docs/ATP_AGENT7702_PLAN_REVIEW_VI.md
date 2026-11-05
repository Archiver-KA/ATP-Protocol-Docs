# Review kế hoạch Privy payment, USD theo chain và CAEM/ATP

Ngày: 2026-09-28. **Review thiết kế; ATP đã regression, App đang triển khai theo chỉ đạo mới nhất.**
Bổ sung đối chiếu luồng MoonPay→Privy→ATP và USD gộp USDT/USDC theo chain.
Giữ các kết luận TimePolicy/rolling từ lượt trước; gross cap riêng token được thay bằng USD_PAR chung.

Phạm vi: đọc source ATP v2.4 tại baseline `48eb785a960ec0332e9c15f90b3960a1b66903c4`,
CAEM người dùng cung cấp và CAEM trong App; sửa [kế hoạch](ATP_EIP7702_UPGRADE_PLAN_VI.md),
[tích hợp App](ATP_AGENT7702_APP_INTEGRATION_VI.md), [test plan](ATP_AGENT7702_TEST_PLAN_VI.md).
Nguồn tài liệu là dữ liệu tham chiếu, không tự cấp quyền ký hoặc triển khai.
Các kết luận review thiết kế bên dưới được lập trước triển khai, không phải bằng chứng runtime.
Nhánh kiểm thử ATP được thực hiện riêng; chỉ đạo mới nhất đã cho phép bắt đầu sửa code App.
Xem [kế hoạch App riêng](SINERA_APP_AGENT7702_IMPLEMENTATION_PLAN_VI.md); kết quả triển khai ATP
được ghi riêng sau khi chạy, không suy từ review này.

## 1. Kết luận đối chiếu CAEM và ATP

| Nguồn | Thực tế đọc được | Hệ quả |
|---|---|---|
| SINERA-DOC atomizer 0.2.0 | Generic commercial time; chưa pin ATP trong manifest; registry conformance cũ pin1.0.0/runtime false | Không xem là spec runtime2.4 |
| App atomizer 0.4.0 | Pin ATP2.1.0 STATIC_2_1_PINNED/runtime false; schema có bốn duration *Seconds | Có mapping khái niệm, chưa đủ compatibility2.4 |
| Safety evaluator CAEM | Kiểm challenge>0, SELLER accept/reaccept>0; thiếu uint64 max, horizon/resolution/session bounds | PASS chỉ là kết quả evaluator hiện tại; adapter2.4 phải kiểm riêng |
| Profiles ngành 1.1.0 | Candidate/advisory, source-bound ở nhiều field, authorityEffect=NONE | Không auto-apply profile vào payload/hash đã ký |
| ATP TimePolicy | Bốn uint64 durations; execution từ ACTIVE, challenge sau executionDeadline | Chuẩn hóa seconds và anchor, không thay contract |
| Session periodSeconds | Fixed buckets từ session.createdAt; Seller spendValue=0 | Không dùng làm rolling sales cap |
| App sales quota đề xuất | Rolling24h/72h/7d, firstACTIVE canonical + all live holds | Là policy automation riêng; không tác động session/lifecycle ATP |

Các timing khác vẫn riêng: intentDeadline (submission), proposalDeadline (revision),
session.validUntil (quyền), ResolutionPolicy.negotiationWindow và 14 ngày chuẩn bị award.
Hết thời gian không tự thực hiện transaction; session hết hạn không hủy Atom đã ACTIVE.

Nguồn cụ thể:
- [ATPTypes](../src/types/ATPTypes.sol), TimePolicy dòng70–75; ResolutionPolicy dòng82–87.
- [IntentValidator](../src/core/IntentValidator.sol), expiry dòng231, mode checks dòng255–259, horizon dòng315–325.
- [AtomCore](../src/core/AtomCore.sol), delegated proposal dòng285–302, activation dòng729–750, seller spendValue dòng779.
- [DelegationManager](../src/delegation/DelegationManager.sol), time bounds dòng280–311, fixed period dòng331, expiry dòng523–533.
- [ArbitrationCaseManager](../src/resolution/ArbitrationCaseManager.sol), dispute clock dòng264–266.
- [CAEM generic schema](<C:/Sinera/SINERA-DOC/Skill/caem-atomizer/assets/schemas/candidate-atom.schema.json>), time dòng126.
- [CAEM App manifest](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/manifest.json>),
  [safety request](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/assets/schemas/time-policy-safety-request.schema.json>),
  [evaluator](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/scripts/evaluate_time_policy_safety.py>).
- [Authorization reference](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/references/TEMPLATE_AUTHORIZATION_DELEGATION_TIMEPOLICY.md>),
  [UI time spec](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/UI_TIME_POLICY_SAFETY_SPEC.md>),
  [timeline projector](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-commit-composer/scripts/project_commit_timeline.py>).

## 1A. Kiểm tra lại Privy, MoonPay và khả năng EVM

Kết luận: Privy có thể là **lớp thực hiện thanh toán EVM** cho Root/Agent. ATP vẫn xác minh actual
caller/payer R hoặc E và Vault pull exact token. MoonPay là on-ramp vào Root.
Hỗ trợ EVM/RPC độc lập khả năng Transfer API, bridging, sponsorship và provider route.

- Privy embedded wallet có thể dùng EVM RPC để gửi calldata ATP. BSC không nằm trong danh sách
  Transfer API hiện đọc không có nghĩa BSC không dùng được Privy wallet/RPC.
- Privy wallet balance API hỗ trợ bsc/bsc_testnet, named hoặc custom contract assets. USD conversion
  chỉ hỗ trợ named-assets query; dùng raw balance/decimals cho USD_PAR App và exact-token execution.
  Không cần đổi sang gated Accounts API để gộp số dư theo chain.
- App-pays support có BSC/testnet nhưng wallet/SDK/policy/7702 path thực vẫn phải kiểm. Với Root EOA,
  giữ explicit sponsor=false và Gas Station riêng; không bật opportunistic Wallet Action sponsorship.
- MoonPay crypto delivery vào Root không là ATP escrow. Core tạo Atom rồi gọi Vault.deposit,
  Vault chỉ chấp nhận đúng Core và safeTransferFrom payer. Naked transfer tới Vault/Core không thay checkout.
- App hiện có auth nhưng createOnLogin off; balances/money actions preview; funding repo/launch provider
  chưa nối runtime. Phải nói “kế hoạch tích hợp” thay vì đã có thanh toán live.
- Root balance và allocated Executor funds là hai nơi khác nhau; refund về Root không tự cấp vốn lại Agent.

Nguồn chính thức đọc ngày28/09/2026:
[EVM support](https://docs.privy.io/basics/react/advanced/configuring-evm-networks),
[wallet transactions](https://docs.privy.io/wallets/using-wallets/ethereum/send-a-transaction),
[wallet balance](https://docs.privy.io/wallets/gas-and-asset-management/assets/fetch-balance),
[Wallet Actions](https://docs.privy.io/wallets/actions/overview),
[Transfer API](https://docs.privy.io/wallets/actions/transfer/overview),
[gas sponsorship](https://docs.privy.io/wallets/gas-and-asset-management/gas/overview),
[MoonPay](https://dev.moonpay.com/widget/on-ramp/overview).
Nguồn source: [SessionExecutor](../src/delegation/SessionExecutor.sol) dòng89–95,130–162;
[AtomCore](../src/core/AtomCore.sol) dòng171–196,658–668;
[EscrowVault](../src/settlement/EscrowVault.sol) dòng115–137.
App evidence chi tiết và file links nằm ở guide10A.

## 2. Các phát hiện và sửa đổi trong tài liệu

“Đã sửa” chỉ có nghĩa sửa thiết kế, không phải tính năng đã chạy.

| ID | Phát hiện/tác động | Xử lý |
|---|---|---|
| REV-01 | Snapshot quota trước đây có thể hiểu chỉ bắt đầu khi ký | Giữ từ admission kể cả chưa ký; reservation cũ grandfather, tính mọi H khi admission mới |
| REV-02 | Một revert/timeout/TTL có thể giải phóng quota trong khi attempt khác còn thực thi được | Chỉ release sau canonical pre-ACTIVE/no-effect và loại trừ mọi attempt; UNKNOWN vẫn giữ |
| REV-03 | Quota snapshot có thể giữ nhầm quyền đã revoke/pause | Recheck live enabled/revision/session/signer trước ký; snapshot không là authority |
| REV-04 | Root eligibility có thể bỏ lọt signer của bên khác | Không có bất kỳ additional signer trên Root; chỉ Agent được 7702 |
| REV-05 | Unlimited có thể bị map thành NO_EXPIRY hoặc mọi ATP bound=0 | Cap App độc lập; UNTIL_TIMESTAMP mặc định và bounds hợp lệ do Root cấp |
| REV-06 | Bản trước giữ first-admission/dayKey qua retry | **Quyết định cũ đã được thay thế**: giữ execution identity, raw events và audit admittedAt; không có day bucket; safe re-admit dùng policy/W/watermark hiện tại |
| REV-07 | Đổi token/session/catalog unit có thể reset quantity | Quantity chung object/unit qua tokens; mapping bảo tồn identity hoặc khóa trước ký |
| REV-08 | Terminal callback tới trước ACTIVE; receiptData không chứa gross/activeAt | Rebuild events canonical, gross từ AtomCreated đối chiếu escrow; timestamp block của firstACTIVE |
| REV-09 | Gate Root bỏ sót chống auto-upgrade Root | G5 bao gồm GAS-17; native grant không bật7702/signer cho Root |
| TIME-REV-01 | Gộp “time policy” thành một timer sẽ trộn commercial/lifecycle/authority/budget | Master5.1 và guide5A tách lớp, nguồn, đơn vị, anchor và điều kiện áp dụng |
| TIME-REV-02 | CAEM PASS2.1 bị hiểu là hợp lệ2.4; schema thiếu uint64/horizon | Pin adapter/schema/vectors2.4; integer chính xác, bounds và full horizon, không đổi nhãn manifest đơn thuần |
| TIME-REV-03 | dueDate−now, business days hoặc checkout bị dùng làm execution duration/activeAt | Chỉ elapsed-from-ACTIVE khi nghĩa thương mại đã được cấp quyền; nguồn tuyệt đối giữ riêng |
| TIME-REV-04 | Profile/sourceBindings từ AI có thể tự cấp hoặc sửa điều khoản | sourceRefs/commercial policy được xác minh; sidecar authorityNONE; không mutate signed hash, không blanket popup từng đơn |
| TIME-REV-05 | Nhầm periodSeconds hiện có là rolling | Giữ fixed session buckets; ROLLING_ACTIVE ở App riêng, seller spendValue0 không là sales meter |
| TIME-REV-06 | HELD hết W sẽ cấp lại quota trước khi đơn cũ ACTIVE | H tính mọi live hold không phụ thuộc tuổi/version; H→C atomic; prefinalACTIVE vẫn H |
| TIME-REV-07 | Block arrival/client clock hoặc index chưa đủ tạo quota giả | t=fully indexed finalized canonical watermark đủ mới, publish snapshot nhất quán; stale/gap khóa readiness |
| TIME-REV-08 | Sửa W/bật cap hoặc đổi version có thể xóa lịch sử | Raw ledger independentW/version; C dùng currentW, H mọi tuổi; fullhistory ít nhất7d+margin, capoff vẫn ghi |
| TIME-REV-09 | Siết cap làm property “usage luôn <=cap” sai | Invariant chỉ cho admission mới; grandfathered exposure có thể >new cap, chặn việc mới và hiển thị rõ |
| TIME-REV-10 | Revision hoặc reorg làm sai activeAt/duration | Event+block canonical, accepted revision terms; deepreorg freeze/rebuild/restoreH khi chưa rõ, dedup mỗi canonical history |
| TIME-REV-11 | UI gọi worker quota là trần toàn bộ Root sales | Atom chưa từng admission báo cáo riêng; Atom đã quản lý vẫn commit khi Root/Buyer hoàn tất bên ngoài; label “bán tự động”, không bảo đảm on-chain |
| TIME-REV-12 | Đúng deadline bị hiểu vẫn được ký hoặc tự hoàn tất | TIME tests T−1/T/T+1, strictbefore vs >=; timeout/award eligibility không tự settlement |
| TIME-REV-13 | LED-18 từng release khi final actor ngoài worker, có thể bỏ sót Buyer reaccept của proposal đã giữ chỗ | Managed provenance theo Atom từ admission đầu, không theo actor cuối; canonical ACTIVE vẫn commit một lần; manual chưa từng admission mới ngoài C/H |

Các phát hiện bổ sung của lượt payment/USD:

| ID | Phát hiện/tác động | Xử lý trong thiết kế |
|---|---|---|
| PAY-REV-01 | Có thể hiểu “Privy thanh toán” là Privy trở thành payer hoặc bỏ caller check | Privy execution provider; human payerR, agent payerE; gas ngân sách App riêng tiền hàng |
| PAY-REV-02 | BSC không có trong Transfer API bị hiểu là không hỗ trợ EVM/payment | Ma trận RPC/balance/sponsor/transfer/bridge/MoonPay/ATP độc lập; checkout qua Privy RPC |
| PAY-REV-03 | Gộp USD bị buộc phụ thuộc gated Accounts | Dùng existing embedded wallet + wallet balance API bsc/testnet; gộp App, vẫn verify raw token addresses |
| PAY-REV-04 | Transfer/provider complete bị ghi nhận đã escrow | Xác minh Core events/Vault escrow/finality; funding, approve, create là các stage riêng |
| PAY-REV-05 | USD tổng làm Atom tưởng chi được nhiều token cùng lúc | Một wholeAtom/một token; E/session theo từng chain/token, Seller terms cho phép trước hash; không auto swap/bridge |
| PAY-REV-06 | Sổ cái family EVM + ticker không xác định chain/token thật | Key chainId/wallet/tokenAddress, metadata pin; registry không nhận fake/wrapped ticker chưa duyệt |
| PAY-REV-07 | Hạn mức USDT và USDC riêng trái yêu cầu UI đơn giản | Shared gross scope Root+chain+USD_PAR; raw18 normalization integer, nominal1:1, giữ raw evidence |
| PAY-REV-08 | Gộp Root/E/escrow hoặc refund làm doublecount/Agent chi tiền chưa cấp | Phân loại placement, liquidity holds riêng Sellerquota, atomic debit snapshot; refundR chờ fundingE |
| PAY-REV-09 | Wallet Action dùng policy khác RPC, có thể bypass hoặc nâng Root7702 | Deny action methods chưa dùng; Root explicit unsponsoredRPC; signerA/G/R tách quyền |
| PAY-REV-10 | Tự cộng/max/min cap token cũ thay đổi lựa chọn của user | Migration cần policyUSD mới được chọn; backfill C/ALLH, giữ live authority và không tạo hai ngân sách |
| PAY-REV-11 | App auth/fixture bị hiểu là onboarding/funding live đã xong | Ghi rõ gaps createOnLogin/balancepreview/runtime; PAY tests yêu cầu evidence thật |
| PAY-REV-12 | Testnet sponsorship bị nhầm MoonPay nạp thẻ live vào testnet | Test tách MoonPay sandbox/route flow khỏi ATP testnet token funding; không bật native default hoặc giả route có sẵn |
| PAY-REV-13 | Hai human checkouts cùng Root có thể ghi đè allowance dù đã giữ đủ liquidity | Coordinator Root theo chain/R và dependency lock token/Vault cho approve0/approve/create+reconcile; đọc lại external nonce/allowance, PAY-28 kiểm hai tab order100/50 |

## 3. Thiết kế hiện tại để review

- Root embedded EOA + Gas Station; Agent embedded7702 + Privy App-pays. Cùng Agent có thể mua/bán
  nhưng buyer delegate/payer=Executor, seller delegate=Agent ở session riêng theo từng chain/token.
  Privy ký/gửi từ ví đúng authority; MoonPay nạp Root, không là escrow hay gas balance.
- Giữ contract, ABI/domain ATP2.4 và compiler release. Nâng App adapter/time validation,
  worker/read model, optional rolling quota, sponsor/Gas Station và các tests tương ứng sau duyệt.
- W=86400/259200/604800 giây; một W cho policy Root-chain. Caps mặc định tắt;
  null/không rule=unlimited,0 invalid; gross trước phí cộng USDT/USDC vào USD_PAR scale18 trên cùng chain.
  Valuation STABLECOIN_PAR_V1 nominal1:1; raw token/decimals còn nguyên, không đổi on-chain amount.
  UI USD theo chain có chi tiết token; quote/marketUSD khác nominal basis.
- C là committed có firstActiveAt trong (t−W,t]; H là mọi live hold. Admission mới cần C+H+new<=cap.
  Watermark finalized/indexed/fresh; quota có thể bảo thủ hơn giờ đồng hồ.
- firstACTIVE từ AtomCreated(stateACTIVE)/OriginalTermsAccepted/RevisionAccepted; proposal chưa ACTIVE.
  Refund sauACTIVE không hoàn quota sớm; record age-out đúng equality t=firstActiveAt+W.
- Policy edit giữ quota snapshot của reservation cũ nhưng không giữ quyền đã tắt.
  Mọi committed tính currentW cho admission mới, không phân theo version cũ.
- Re-admission không còn ngày gốc, không tạo identity mới; backfill/history gate bắt buộc khi đổiW/capon.
  Atom đã admission giữ managed provenance; Root/Buyer finalizer bên ngoài không làm mất usage.
- Bốn TimePolicy durations không đổi; session expiry và dispute time vẫn có mốc độc lập.
  Agent không cần user xác nhận lại từng đơn đã được commercial policy/session cho phép.

## 4. Những gì chưa được chứng minh

Đây là release blockers của giai đoạn triển khai, không là yêu cầu triển khai ngay:

| Mục | Evidence còn thiếu | Gate |
|---|---|---|
| CAEM→ATP2.4 | Adapter thực, schema chuẩn, source-bound mapping, hash/horizon/session/time boundary vectors | G1/G2 |
| First7702/Privy | Agent mới0native upgrade/mua/bán với TEE, signer policy, sponsor thật; caller/inner success | G1/G4 |
| Worker/rolling ledger | USD_PAR chung tokens, exact normalization, DB atomicity, liquidity holds, complete index/watermark, history và migration/reorg | G2/G3 |
| Funding/payment | MoonPay route/repository/launch provider, Privy wallet RPC/balance, payer exact-token, multi-token session binding và Core/Vault evidence | G1/G2/G6 |
| Root lifecycle gas | Setup/funding/revoke/reclaim/direct action0native; không backend Root signer hoặc auto-upgrade Root | G5 |
| Chain/runtime pins | Core/config/token/SDK/delegate/finality/freshness/history margin và kết quả riêng từng chain | G1/G6 |
| Production | Security review implementation, ngân sách, cảnh báo, kill switch và recovery drill | G7 |

Test plan có **158 test ID duy nhất**, gồm 30 PAY cases, 24 CAP cases, 26 TIME cases,
13 properties và 8 gates G0–G7; số ID được kiểm tra riêng ở giai đoạn review thiết kế.
Đây là kế hoạch kiểm thử, **không phải số tests đã pass**. Test mock/etch không
thay bằng chứng transaction7702 thật. Những ATP timing tests hiện có được viện dẫn làm regression
cần chạy sau duyệt. Cập nhật mới: full local regression ATP đạt 367/367 trên 23 suites,
gồm 27 Seller tests; đã biên dịch sạch bằng output/cache riêng và xác minh bytecode đầy đủ. Xem
[bằng chứng triển khai](ATP_AGENT7702_IMPLEMENTATION_STATUS_VI.md); App/provider chưa triển khai.

## 5. Trạng thái đọc chéo

Đã có hai lượt kiểm tra nguồn độc lập: CAEM/source-authority và ATP lifecycle/session timing.
Một lượt độc lập kiểm tra rolling/quota đã chỉ ra watermark, grandfathered usage và history coverage;
những điểm đó đã đưa vào master/guide/test plan. Lượt TimePolicy trước đã sửa và kiểm tra lại
TIME-REV-13 về managed Atom/actor cuối. Lượt mới có hai kiểm tra nguồn độc lập: App funding/payment
và ATP payer/escrow. Đọc chéo bản payment/USD cuối đã hoàn tất, gồm kiểm lại PAY-REV-13 về
allowance concurrency của Root và PAY-28 hai checkout song song. Không còn lỗi thiết kế đáng kể
được tìm thấy trong phạm vi đọc chéo này. Các release blockers ở phần4 còn nguyên;
367 kết quả Foundry local không thay kết quả provider/runtime 7702 thật.

Bộ tài liệu giữ rolling canonical firstACTIVE, thay gross cap từng token bằng shared USD_PAR và
thống nhất Privy execution provider. Lựa chọn UTC first-admission vẫn đã được thay thế.
Trạng thái tiếp theo vẫn là người dùng kiểm tra tài liệu trước khi triển khai.
