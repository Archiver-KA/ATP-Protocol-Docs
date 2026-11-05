# CAEM và mức sẵn sàng xây backend App

Ngày đánh giá: **08/10/2026**. Cơ sở nghiệp vụ: phần giải thích mới của người dùng về listing, freelance milestones, hợp đồng nhiều khoản thanh toán/nhiều đối tác và subscription tự mua theo kỳ.

**Kết luận: đủ nền tảng để bắt đầu xây backend lõi và MVP cho bốn luồng này.** Không cần nghiên cứu lại 12 domain hoặc xây một contract riêng cho mỗi domain. Tuy nhiên, các tài liệu hiện có chưa phải một bộ đặc tả backend duy nhất đã thống nhất toàn bộ schema, quyền, lịch, trạng thái và điều kiện thực thi. Phần cần hoàn thiện là hợp đồng dữ liệu và cách thực thi dùng chung giữa Agent, App và ATP.

“Thiếu giá, ví, mandate hay ngày của một giao dịch cụ thể” là việc backend phải thu thập lúc sử dụng; **không phải lý do chặn việc xây backend**. 36 candidate BLOCKED trong báo cáo trước là trạng thái của các ví dụ chưa được điền/duyệt, không phải kết luận rằng CAEM hoặc 12 domain chưa dùng được để phát triển App.

## 1. Cách hiểu thống nhất

CAEM dùng để Agent diễn giải yêu cầu/hợp đồng, lập plan, đề xuất mẫu và sắp xếp các Atom. Người dùng duyệt điều khoản và quyền; ứng dụng kiểm tra, tạo yêu cầu thanh toán hoặc lập lịch; Root/delegate hợp lệ thực thi từng Atom. Mỗi Atom có số tiền, đối tác, vòng đời và dispute window riêng.

```mermaid
flowchart LR
    S[Listing / yêu cầu / hợp đồng] --> P[CAEM Plan có phiên bản]
    P --> T[AtomTemplate và các khoản thanh toán dự kiến]
    T --> R[PaymentRequest hoặc kỳ mua cụ thể]
    U[Người dùng duyệt terms / mandate] --> R
    R --> C[Chuẩn hóa intent + kiểm quyền + cấp vốn]
    C --> A[Atom A trên ATP]
    C --> B[Atom B trên ATP]
    C --> D[Atom kỳ tiếp theo]
    G[Delegation đã được Root cấp] --> C
```

Backend nên phân biệt bốn record, dù UI có thể gọi ngắn gọn là “Atom”:

| Record | Ý nghĩa |
|---|---|
| **AtomTemplate / listing template** | Mẫu điều khoản có biến: buyer, lượng mua, kỳ, giá/quote, thời gian và quyền được phép. Chưa escrow. |
| **PlannedAtom / PaymentRequest** | Một khoản dự kiến hoặc yêu cầu gửi đối tác; có người nhận yêu cầu, terms snapshot, expiry, approval state. Chưa mặc định tồn tại trên chain. |
| **ExecutionOccurrence / ExecutionIntent** | Một lần mua/milestone/kỳ cụ thể đã chuẩn hóa; có identity chống trùng, tham chiếu quyền và dữ liệu thực thi. Record này không tự cấp quyền. |
| **ATP Atom** | Được tạo cùng escrow bằng transaction thành công; từ đó lifecycle canonical thuộc ATP. |

Plan chứa/điều phối nhiều record này; không cần một mega contract. Plan có thể đồng thời chứa Atom đã hoàn tất, Atom đang dispute và các khoản chưa đến kỳ. Backend chỉ tổng hợp tiến độ; không ép tất cả child Atom về một trạng thái chung.

App có thể chuẩn bị sẵn nhiều PlannedAtom và hiển thị chuỗi thanh toán tương lai. Việc chuẩn bị dữ liệu không bắt buộc tạo/fund tất cả Atom trên chain ngay lúc lập plan; thời điểm materialization do policy của từng khoản/kỳ quyết định.

## 2. Đối chiếu bốn ví dụ

### Listing một product

**Có đủ ngữ nghĩa để triển khai.** Seller tạo listing và template: product/variant, lượng chào, đơn vị, đơn giá, policy thời gian, rule chọn buyer/quantity, cơ chế seller consent. Nếu dùng tự động hóa, người có quyền duyệt delegation phù hợp.

Buyer chọn quantity → backend lấy đúng listing version, quote số tiền, bind buyer/seller → kiểm quyền → tạo và fund một Atom cho lần mua. Listing không phải tài sản escrow, và giá catalog không tự trở thành chữ ký của seller.

Với ví dụ 1.000 đơn vị, $10/đơn vị:

- `listing.quantityOffered = 1000`, `unitPrice = 10`, có đơn vị và currency rõ.
- Lần mua chọn `purchaseQuantity = 1`; tổng trước các điều chỉnh theo policy là `1 × 10`.
- Nếu dùng AssetRegistry, transaction dùng `quantity=1` theo scale của asset và assetId hợp lệ. Nếu chỉ biểu diễn payment/service bằng metadata, giữ commercial quantity=1 ở App và runtime quantity=0 theo nhánh không allocation.
- `grossValue` là tổng ERC20 base units đã được thỏa thuận, không phải trường đơn giá. Ví dụ **chỉ khi** quote xác nhận gross 10 USDT test và token có 6 decimals thì raw gross = `10000000`. USD không tự đổi thành USDT; phải chốt token/FX/fee basis.
- Atom quantity=1000 đã được tạo không phải một giỏ cho nhiều buyer rút từng đơn vị. Mỗi purchase có Root, tiền và finality riêng.

Seller consent có hai đường khả thi: seller ký exact intent để create với acceptance NONE; hoặc create ở PENDING_ACCEPTANCE rồi seller/seller-delegate accept. Một chữ ký catalog chung không thay được chữ ký exact intent. Với nhánh SELLER, escrow có trước; inventory reservation on-chain xảy ra ở acceptance, nên backend phải xử lý cạnh tranh tồn kho và pending request.

### Freelance có nhiều milestone

**Có đủ ngữ nghĩa để triển khai luồng chính.** Một Plan chứa nhiều PlannedAtom; mỗi milestone có deliverable, amount/quote, buyer/seller, điều kiện gửi/fund, acceptance criteria và time policy riêng. App gửi payment request cho buyer; buyer hoặc buyer-delegate có quyền tạo/fund từng Atom.

Có thể gửi toàn bộ yêu cầu ngay hoặc gửi từng mốc khi gate thỏa mãn. Phải ghi rõ dependency là “sau khi mốc trước được funded”, “đã nghiệm thu”, “đã finalized RELEASE” hay chỉ “đến ngày”. Đây là những điều kiện khác nhau; generic `REQUIRES` chưa đủ để worker lựa chọn.

Không mặc định mốc 1 bị dispute thì mốc 2 cũng hủy. Điều này phải do policy của plan quyết định cho **các hành động tương lai**; không rewrite finality của Atom đã hoàn tất.

### Hợp đồng ba ngày, hai khoản thanh toán hoặc hai đối tác

**Có thể biểu diễn và triển khai.** Agent trích hai nghĩa vụ thanh toán có finality độc lập, giữ nguồn clause và tạo hai PlannedAtom. Mỗi khoản có bên chịu nghĩa vụ chi/rootBuyer, người nhận/rootSeller, amount, due condition và policy riêng; payer kỹ thuật có thể là executor cấp vốn thay Root. Hai khoản có thể bind hai counterparty khác nhau; không đặt một rootSeller toàn plan rồi áp cho mọi child. Session chỉ cho một counterparty exact không được tự nới sang đối tác thứ hai; có thể dùng grant/session riêng cho từng đối tác.

Thời hạn hợp đồng ba ngày không tự động là executionDuration=ba ngày cho cả hai Atom. Cần tách ngày đến hạn nộp tiền, thời gian thực hiện nghĩa vụ và cửa sổ dispute. Chỉ tách thành hai Atom khi thực sự có hai khoản độc lập; không áp máy móc “một clause bằng một Atom” nếu clauses cùng mô tả một khoản.

“Gửi Atom để thanh toán” là thao tác App gửi yêu cầu/terms cho đúng đối tác. Core không có một Atom chưa escrow để buyer nạp tiền tùy lúc sau đó: native creation là create-and-escrow. UI có thể dùng cùng nhãn Atom nhưng DB phải biết nó đang ở giai đoạn nào.

### Subscription và auto-renew

**ATP hiện tại hỗ trợ việc tạo các Atom độc lập qua delegation; không cần duyệt lại mỗi kỳ khi vẫn nằm trong mandate hợp lệ.** Mô hình đúng là:

1. Có listing/template gói, giá theo unit, policy kỳ và capacity/quota.
2. Lần đăng ký chọn quantity=1 và chốt subscription rule.
3. Buyer duyệt mandate và cấp session với đúng action, counterparty, token, object/policy scope, quantity/value/time bounds và thời hạn/ngân sách.
4. Scheduler đến kỳ tạo occurrence mới, kiểm rule và session còn hiệu lực, compile intent, kiểm funding, rồi thực thi.
5. Retry cùng occurrence giữ identity/salt; kỳ mới dùng identity/salt mới. Receipt canonical cập nhật trạng thái App.

**Quyền tối thiểu để tự mua là BUY_CREATE_AND_ESCROW.** Không tự kèm BUY_CONFIRM_COMPLETION hoặc BUY_REACCEPT_TERMS. Seller auto-accept là quyền riêng do seller cấp; buyer grant không thay seller grant. Không có delegated openDispute trong runtime này.

SessionExecutor hiện tại cần được cấp vốn và chỉ forward create-with-session. Nó không tự kéo token từ Root nhờ một allowance, và không phải executor chung cho mọi seller/buyer lifecycle action. Backend phải có funding/top-up và đường thực thi đúng cho từng action.

Một số chi tiết phải chốt trước khi bật renewal:

- Calendar month, timezone, anchor ngày 29/30/31, grace/retry/catch-up, cancel và thay giá. `periodSeconds` là budget period theo số giây từ session creation; không thay lịch tháng.
- Khi objectRef/commercialPolicyHash/assetId đổi theo kỳ, session exact scope cũ có thể không còn khớp. Dùng stable product/policy identity khi phù hợp, hoặc scope/authorization mới được duyệt. Không tự nới wildcard khi gặp lỗi.
- Mua một lần mỗi tháng là policy của App + occurrence idempotency. Session budget chỉ giới hạn khoản chi theo bounds; không tự bảo đảm chính xác một purchase/calendar-month.
- “1.000 đơn vị” là tổng hàng bán một lần, capacity mỗi kỳ, active seats hay usage quota? Phải chọn rõ. SaaS capacity có thể cần ledger theo kỳ; inventory ATP đã consume không tự refill vào tháng sau.
- Đổi giá, quantity, counterparty hoặc policy ngoài mandate thì dừng/đòi approval mới; thiếu vốn hoặc session bị revoke thì ghi failed/deferred theo policy, không tạo giao dịch trùng để thử mù.

## 3. TimePolicy cần hiển thị đúng trên App

| Dữ liệu | Ý nghĩa App/backend |
|---|---|
| `paymentDueAt` | Khi nào đối tác phải fund khoản thanh toán. Là clock nghiệp vụ. |
| `servicePeriodStart/End`, `milestoneDueAt` | Lịch dịch vụ/giao việc đã thỏa thuận. Có thể là timestamp tuyệt đối. |
| `intentDeadline` | Hạn được phép submit create; không phải hạn hoàn tất Atom đã tạo. |
| `acceptanceWindow/reacceptanceWindow` | Khoảng seller chấp nhận và buyer reaccept revision; không phải cửa sổ nghiệm thu kết quả. |
| `executionDeadline` | Activation timestamp + executionDuration; bắt đầu được mở dispute. |
| `challengeDeadline` | executionDeadline + challengeWindow; hết cửa sổ mở dispute và đủ điều kiện active timeout. |
| `finalizedAt` | Thời điểm transaction thực tế đưa Atom tới finality; có thể sớm hơn timeout hoặc muộn hơn nếu dispute. |

Trước activation, App có thể hiển thị duration/công thức và dự kiến, nhưng không được hứa một thời điểm kết thúc cố định bằng cách bỏ qua lúc buyer fund hoặc seller accept. Sau activation, indexer tính/kiểm deadline từ dữ liệu canonical. Nếu hợp đồng yêu cầu lịch tuyệt đối, backend phải chọn rõ chính sách materialization và xử lý accept/payment đến muộn; không âm thầm kéo dài lịch hợp đồng.

Vẫn phải giữ semantics ATP: buyer confirm có thể trước executionDeadline; openDispute chỉ trong `[executionDeadline, challengeDeadline)`; ACTIVE timeout RELEASE cho seller sau phí. Nếu đã DISPUTED, challengeDeadline không còn là ngày chắc chắn thanh toán. Đây là thông tin cần trình bày khi duyệt terms, không phải lý do bác bỏ mô hình plan/milestone.

## 4. Mười hai domain dùng chung backend được đến đâu?

| Domain | Lát cắt có thể xây trên backend chung | Profile/rule cần bổ sung hoặc nối hệ thống ngoài |
|---|---|---|
| Product/procurement | Listing → quote → purchase/lot → Atom | Variant/unit scale, nguồn kho, partial receipt/acceptance, retry khi hết kho. |
| API | Gói quota/prepaid hoặc bill usage đã chốt | Meter provenance, dedup, kỳ đo, overage và unit conversion. |
| Services/freelance | Plan → milestone payment requests → từng Atom | Acceptance criteria, dependency predicate, scope-change/recovery policy. |
| Compute/cloud | Reservation charge, fixed slot hoặc metered bill | Scheduler tài nguyên, capacity ledger, meter và cutoff. |
| Construction | Payment milestones, retention payout, variation | Ai chứng nhận khối lượng, gate release retention, cách tính net/fee. |
| Insurance | Premium theo kỳ, khoản claim đã được duyệt | Coverage/claim determination và payee approval; CAEM không tự quyết định claim. |
| RWA | Purchase cash leg, coupon, redemption | Registry/custody/eligibility source và event gate; không tự coi payment là legal title. |
| Subscription/SaaS | Enrollment → approved mandate → recurrence → Atom mỗi kỳ | Calendar, capacity/quota theo kỳ, price change, cancellation, funding/retry. |
| MSA/SOW | MSA context → SOW plan → milestone Atoms | Inherited terms/version và action-specific approval; tránh override policy ngầm. |
| Framework/call-off | Standing terms → call-off → một/nhiều purchase Atoms | Aggregate cap liên order/session và award/release-order approval. |
| Lease/rental | Tiền thuê theo kỳ, damages hoặc hoàn cọc đã chốt | Booking/return/inspection; custody cọc default-refund cần cơ chế riêng nếu được yêu cầu. |
| Employment/confidentiality | Payroll/phí kỳ/reimbursement đã duyệt | Payroll/timesheet authority; nghĩa vụ bảo mật liên tục không bị ép thành payment Atom. |

Các gate ngoài chain là một phần của profile/workflow backend. Không cần đem tất cả logic domain vào AtomCore. Domain nào chưa có provider hoặc authority cụ thể vẫn có thể dựng schema, workflow và adapter boundary; chỉ giữ disabled bước execution phụ thuộc phần chưa được bind.

## 5. Đã có dữ liệu gì, còn phải chốt gì?

Kiểm tra không chỉ dựa vào thư mục Skill. Tài liệu bổ sung tại Metadata/UI và bộ SNR đã định nghĩa nhiều phần backend:

| Lớp | Đã có trong nguồn | Phần phải hoàn thiện cho bản implementation |
|---|---|---|
| Ngữ nghĩa CAEM | Principal/object/obligation, standing intent, relations, evidence, 12 domain references | Domain-to-template mapping và kiểm invariant trên graph cụ thể. |
| Form/listing/plan | Metadata v0.3 có 322 fields, 18 forms, 13 time templates, 13 plan changes; có unit price, offered quantity, milestone, recurrence, plan/version/approval refs | Chọn field contract chuẩn, persistence/API shape và cross-domain mapping; 10 UI domains không tự đồng nhất với 12 atomizer domains. |
| App identity/API | SNR-06.1/07/07.1 có identity/wallet, request classes, auth/resource scope, outbox/idempotency và projection | Bind implementation thực tế và thêm/thống nhất CAEM aggregate records; không viết lại toàn bộ kiến trúc từ đầu. |
| Automation | SNR-10.1 có PlannerRule, ExecutionIntent, ExecutionOccurrence, ExecutionAttempt, preflight/execute/reconcile và recurring flow | Chốt schema/DB constraints, calendar semantics, salt derivation, exact session/executor binding và worker tests. |
| ATP runtime | Source/types và deployment 2.4 hiện có | SDK/adapter compile dùng đúng source/hash/ABI; không lấy payload LLM làm calldata trực tiếp. |
| Domain completion | Có phân tích settlement/evidence/authority | Định nghĩa rõ outcome nào mở bước nào; reconcile fee/net nhận thực tế. |

**Sáu gói việc chung cần chốt trước khi bật execution:**

1. **Record contract có phiên bản:** Plan, AtomTemplate, PaymentRequest, Approval/Mandate, ExecutionOccurrence, ExecutionAttempt, AtomProjection; liên kết đúng plan/template version và counterparty từng child.
2. **Compiler/validator quyết định được:** quantity/unit/price/token/fee; TimePolicy; exact enum/hash; graph refs/dependency predicates; không cho unknown hoặc sai kiểu đi qua runtime boundary.
3. **Authority binding:** app approval → Root signature/session thật, action masks, scopes, revocation, signer/executor/funding. User approve một lần cho recurring không đồng nghĩa mọi thao tác đều được tự động.
4. **Schedule và business-time rules:** calendar vs elapsed time, activation-relative vs absolute deadline, late payment/acceptance, skipped/failed/catch-up occurrences.
5. **Order/inventory/capacity và change policy:** snapshot terms, availability/reservation, quantity từng purchase, capacity theo kỳ, giá mới, cancel tương lai, replacement/recovery.
6. **Execution/reconciliation:** stable occurrence identity/salt, database uniqueness, transaction attempt tracking, timeout/reorg/finality xử lý rõ; request gửi được không đồng nghĩa escrow/finalized thành công.

Đây chủ yếu là **hợp nhất và cụ thể hóa các bản thiết kế đã có**, không phải sáu khái niệm hoàn toàn chưa được nghiên cứu. Có thể triển khai từng gói theo lát cắt product → milestone/contract → recurring, dùng cùng backend.

Schema CAEM hiện tại là analytical IR, cho phép nhiều trường mở. Schema pass chưa đủ làm validator cho execution: cần kiểm range/type exact, reference resolution, graph consistency và quyền thực tế. Không “siết” draft đến mức Agent không biểu diễn được unknown; dùng validation stage riêng cho draft, approved template và executable occurrence.

Đã inventory 61 JSON schemas và chạy 9 probe offline để xác định ranh giới validation: 7 payload được nhận, 2 control bị từ chối. Trong số payload được nhận có graph rỗng mang nhãn MATERIALIZABLE, giá trị EXACT sai kiểu và reference không tồn tại. Đây là bằng chứng cần validator ở execution boundary, không phải kết quả pass của backend hay lỗi trong AtomCore. Xem [schema review](C:/Sinera/ATP/reports/caem-backend-readiness-20261008/schema-gap-review.md) và [kết quả probe](C:/Sinera/ATP/reports/caem-backend-readiness-20261008/schema-boundary-probes.json).

## 6. Tiêu chí nghiệm thu MVP theo đúng ví dụ người dùng

1. Listing 1.000 units: hai buyer mua một unit tạo hai Atom riêng, không sửa quantity/root của Atom đã có; race tồn kho xử lý đúng.
2. Freelance hai milestones: gửi hai payment requests, buyer fund từng khoản; dispute một Atom không làm sai history của Atom còn lại.
3. Contract ba ngày/hai khoản: đúng source clause, amount, counterparty và các clock; thử cả hai recipient khác nhau.
4. Late funding/late seller acceptance: deadline trên UI khớp activation thật, không hiển thị dự kiến như timestamp canonical.
5. Monthly renewal: approve một lần, tạo kỳ 1/kỳ 2 trong bounds; không bật completion/reaccept permission ngoài approval.
6. Scheduler delivery lặp hoặc RPC timeout: cùng kỳ không tạo hai khoản chi; reconcile trước khi retry.
7. Revoke, hết hạn, thiếu vốn, đổi giá vượt cap: không phát sinh khoản mua trái mandate; hiện đúng trạng thái App.
8. Calendar tháng 28/29/30/31 ngày và capacity kỳ mới: đúng policy đã chọn, không dùng 30 ngày làm tháng mặc định.
9. Thay template/plan version: Atom cũ giữ snapshot; kỳ tương lai chỉ dùng terms nằm trong approval còn hiệu lực.
10. Receipt/settlement: đối soát gross, fee, net, state/outcome và thời điểm thật; funding thành công không bị trình bày là nghiệm thu dịch vụ.

Các kiểm thử này là acceptance cần cho backend, **chưa được chạy bằng việc đọc tài liệu hoặc chạy 12 synthetic probes trước đó**. Nhiệm vụ đánh giá này không deploy backend hay gửi giao dịch.

## 7. Nguồn và điều chỉnh phạm vi báo cáo trước

Đối chiếu chi tiết bốn luồng thương mại và các record ứng dụng nằm trong [commercial-flow-review.md](C:/Sinera/ATP/reports/caem-backend-readiness-20261008/commercial-flow-review.md). Phân tích action masks, scopes, bootstrap/funding executor, inventory và các clock nằm trong [runtime-automation-review.md](C:/Sinera/ATP/reports/caem-backend-readiness-20261008/runtime-automation-review.md).

- [Atomizer và 12 domain](C:/Sinera/SINERA-DOC/Skill/caem-atomizer/SKILL.md): semantic decomposition và independent finality.
- [Metadata/UI v0.3](<C:/Sinera/SINERA-DOC/Matrix metadata/CAEM_Metadata_UI_v0_3_README.md>) và [JSON](<C:/Sinera/SINERA-DOC/Matrix metadata/CAEM_Metadata_UI_v0_3.json>): các fields/plan/time/form đã có; chưa phải runtime backend.
- [SNR-07.1](<C:/Sinera/SINERA-DOC/Orina upgrade Sinera/SINERA Migration Specs/SNR-07.1-concrete-api-service-contract.md>): API, authority, command adapter, idempotency và projection.
- [SNR-10.1](<C:/Sinera/SINERA-DOC/Orina upgrade Sinera/SINERA Migration Specs/SNR-10.1-delegation-ai-caem-concrete-execution-contract.md>): recurring/AI/CAEM execution contract.
- [ATPTypes](C:/Sinera/ATP/src/types/ATPTypes.sol), [AtomCore](C:/Sinera/ATP/src/core/AtomCore.sol), [DelegationManager](C:/Sinera/ATP/src/delegation/DelegationManager.sol), [SessionExecutor](C:/Sinera/ATP/src/delegation/SessionExecutor.sol): runtime cần bind khi implement.

Thư mục Skill người dùng cung cấp là bộ atomizer 0.2.0 được chỉnh local để tham chiếu ATP 2.4. [Roadmap 27/09](C:/Sinera/SINERA-DOC/ATP_2.4_Integration_Roadmap_2026-09-27/README.md) còn trỏ đến suite 0.6.0, atomizer 0.4.0 và composer 0.5.0; package sources của bộ đó chưa được kiểm trực tiếp trong đánh giá local này. Vì vậy không kết luận “toàn Sinera không có composer”. Trước khi chốt release implementation, chọn đúng collection/artifact sẽ dùng thay vì trộn các phiên bản.

Tương tự, [DECISIONS_AND_BLOCKERS D-04](C:/Sinera/SINERA-DOC/ATP_2.4_Integration_Roadmap_2026-09-27/DECISIONS_AND_BLOCKERS.md) ghi canonical supply-risk root đã được xác định cho suite 0.6.0. BLOCKED trong conformance 0.1.0 ở báo cáo trước phải hiểu là **snapshot legacy/local đó**, không được dùng làm blocker toàn hệ thống hoặc blocker bắt đầu backend.

Quyền authority testnet cùng controller vẫn là giới hạn của topology kiểm thử. Nó không ngăn việc dựng kiến trúc phân quyền backend, nhưng không được dùng làm bằng chứng đã có nhiều bên độc lập trong production.
