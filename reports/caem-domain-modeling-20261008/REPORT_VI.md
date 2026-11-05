# CAEM → Atom trên BSC Testnet: mô hình domain, quyền và TimePolicy

Ngày: **08/10/2026**. Nguồn đầu vào: `C:\Sinera\SINERA-DOC\Skill` và `C:\Sinera\SINERA-DOC\caem-commercial-shared`. Runtime đối chiếu: **ATP 2.4.0 / BSC Testnet chain 97**.

Đã mô hình hóa **12 domain thành 36 candidate**, tách **52 yêu cầu authority theo fact**, đối chiếu quyền và đồng hồ với code/deployment ATP, rồi cập nhật tài liệu đang sử dụng sang runtime 2.4.0. Các candidate là template thiết kế: chưa có hợp đồng, danh tính, mandate, giá và lịch của giao dịch thực tế nên vẫn **BLOCKED trước materialization**. Trạng thái này giữ nguyên sự thiếu dữ liệu; không phải lỗi schema hay một giao dịch thất bại.

**Điểm quan trọng nhất:** tách authority thành các địa chỉ chưa đủ để chứng minh độc lập người điều khiển. Testnet hiện có ba ví authority nhưng cùng một owner là seller/admin. Mô hình và tài liệu ghi `controllerSeparation = NOT_ACHIEVED`; không tuyên bố đã tách quyền vận hành bằng việc sửa tài liệu.

## 1. Runtime được dùng và phạm vi chứng minh

| Thuộc tính | Giá trị |
|---|---|
| AtomCore | [0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c](https://testnet.bscscan.com/address/0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c) |
| Chain / protocol | 97 / 2.4.0 |
| Config ID | `0x7abc539244cf4517dc09c0ea4bb3458eddecf79a2c37249e740da03f3d5b36bd` |
| Trạng thái creation | `paused = false` tại snapshot kiểm tra |
| Đối chiếu code | 16 runtime hashes khớp evidence deployment v3; 64 source bindings hiện tại khớp v3 |
| Kiểm tra mới | 12 synthetic creation probes, 17 expected reverts, 27 state/hash checks; read-only `eth_call` |
| Tác động của nhiệm vụ này | Không broadcast giao dịch; không tạo Atom/escrow tồn tại trên chain; không đổi pause hoặc quyền on-chain |

Lần kiểm tra cuối dùng finalized block **135502318**. Block/hash/timestamp và đầu vào ABI được ghi trong [testnet-readonly-results.json](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/testnet-readonly-results.json) và [technical-fixtures.json](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/technical-fixtures.json). `eth_call` mô phỏng caller, không chứng minh việc sở hữu khóa hay ký chấp thuận nghiệp vụ.

Mỗi probe gắn domain ID và hash model, nhưng dùng **fixture kỹ thuật riêng**: 1 USDT test, `quantity=0`, `SELLER`, `ROOT_ONLY`, `EITHER_ROOT`; thời gian thử là `(300,120,600,300)` hoặc `(300,120,0,300)` giây. Chúng kiểm encoding, policy validation và mô phỏng `createAndEscrow` tới PENDING_ACCEPTANCE. Đây không phải compiler biến toàn bộ CAEM IR thành giao dịch được phê duyệt, và không chứng minh giao hàng, nghiệm thu, claim insurance hay title RWA.

Evidence live trước đó gồm 28 Atoms / 142 giao dịch và các nhánh đã báo trong [kết quả deployment](C:/Sinera/ATP/deployments/bsc-testnet-20261008/RESULTS_VI.md). Mỗi model tham chiếu primitive liên quan trong evidence này, với nhãn rõ **generic primitive, không phải live scenario của domain**. Không cộng các giao dịch cũ vào kết quả mới.

## 2. Ba lớp phải giữ riêng

```mermaid
flowchart LR
    A[Skill: observation / candidate / finding] --> B[CAEM IR và kiểm tra thiếu dữ liệu]
    B --> C[Chủ thể có mandate theo từng hành động]
    E[Carrier / meter / inspector / registry] --> C
    C --> D[Chữ ký Root hoặc session có scope]
    D --> F[AtomCore: state + actor + policy + clock]
    F --> G[SettlementEngine / Vault / AssetRegistry]
    C --> H[Quyết định hoặc chứng nhận ngoài chain]
```

Skill có `authorityEffect=NONE`. Bằng chứng có provenance vẫn chưa tự trở thành quyết định. `commercialPolicyHash`, `objectRef`, `profileId` cam kết/tham chiếu nội dung, không làm Core thực thi tất cả điều khoản nằm trong nội dung đó. Quy tắc domain bổ sung phải ghi là **application gate**, không giả thành predicate on-chain.

**Candidate → materializable** chỉ sau khi biết đủ principal, beneficiary, quantity, số tiền exact, token/base units, fee allocation, từng authority/mandate, bằng chứng bắt buộc, lịch và hậu quả timeout. **Materializable → executed** còn cần authorization thật, config/token hợp lệ, balance/allowance, state transition và receipt chain.

## 3. Ma trận quyền

| Vai trò | Quyền đúng / điều kiện | Không được suy ra |
|---|---|---|
| Commercial commitment approver | Phê duyệt scope, giá, counterparty, thời gian theo mandate tổ chức | Không tự là ví Root hoặc signer |
| Root buyer | Consent mua/chi tiền; reaccept; confirm nếu mode cho phép; mở dispute trong cửa sổ | Không tự là người trả gas, người cấp token, inspector hoặc AI |
| Root seller | Consent/accept/propose; nhận seller payout | Seller accept là chấp nhận điều khoản, không phải buyer nghiệm thu |
| Wallet signer/controller | Ký/gọi đúng Root wallet theo cơ chế ví | Một địa chỉ khác không chứng minh controller khác |
| Payer | Account bị Vault debit; phải bằng caller trực tiếp của Core khi create | Không giành quyền buyer hoặc quyền nhận refund |
| Refund beneficiary | Luôn `rootBuyer` | Không redirect về sponsor/executor vì đã cấp vốn |
| Delegate | Session do đúng Root tạo; đúng action mask, scope, budget và thời hạn | Không có quyền chung cancel, mở dispute, ra award hoặc quản trị |
| SessionExecutor/operator | Operator kích hoạt; Core thấy executor là caller/delegate/payer | Operator không tự được nhận các quyền Root khác |
| Observer | Ghi nhận evidence có nguồn và timestamp | POD/WMS/meter không tự complete hoặc dispute |
| Business acceptance authority | Quyết định nghiệm thu trong phạm vi hợp đồng | Chưa có quyền Core confirm nếu chưa là Root hoặc delegate đúng action |
| Domain fact authority | Mỗi fact có authority riêng: quality, registry, custody, eligibility, claim, payroll… | Không dùng một certifier chung cho tất cả truth domains |
| Sinera approval authority | Ký route Sinera–buyer hoặc Sinera–seller | Không thay execution-authority caller |
| Sinera execution authority | Caller bắt buộc của hai route có Sinera | Chữ ký approval không cho relayer tùy ý gọi route này |
| Case authority | Attest filing theo đúng case/proceeding | Không tự quyết payout |
| Award committee | Proof của hai member khác địa chỉ trong committee 3 người | Threshold 2 địa chỉ không chứng minh 2 controller độc lập |
| Keeper / TimeExecutor | Gọi timeout khi đủ state/time | Không xác minh performance và không lựa chọn payout tùy ý |
| Governance/admin/issuer | Quyền cấu hình/module/asset theo vai trò cụ thể | Không mặc nhiên là người nghiệm thu hoặc resolver của mọi Atom |

Căn cứ đầy đủ cho từng selector, caller, signer và scope nằm ở [runtime-authority-timepolicy.md](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/runtime-authority-timepolicy.md) và [binding kỹ thuật đã cập nhật](C:/Sinera/SINERA-DOC/caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md).

### Cash direction: nghĩa vụ thương mại và tên Root

Ở giao dịch mua dịch vụ, khách thường là `rootBuyer`, nhà cung cấp là `rootSeller`. Với khoản bảo hiểm chi trả, coupon, hoàn cọc đã chốt hoặc credit sau finality, **người phải trả là rootBuyer/payer; người được nhận là rootSeller** của Atom chi trả mới. `RELEASE` trả người nhận. `REFUND`/`CANCELLED` trả escrow lại rootBuyer và **không chứng minh nghĩa vụ chi trả đã hoàn thành**.

CAEM có thể tách nghĩa vụ delivery và payment để phân tích, nhưng consideration đã được escrow trong một sale Atom không được tạo thêm một payment Atom trùng tiền. Chỉ tạo đơn vị mới khi có nghĩa vụ độc lập, kỳ mới, correction/recovery được authorize hoặc amount mới được xác định.

### Trạng thái quyền hiện có và mô hình tách quyền đề xuất

Approval `0xc468…41f2`, execution `0x9a3a…fe3a`, case `0xfe48…bee6` là ba contract khác nhau, đồng thời làm ba award seats. Cả ba trả `owner() = 0x282Be18838D7079C215F49749a9606d77e00888b`, trùng seller/admin test. Vì vậy một controller hiện có thể điều khiển các bước này.

Mô hình đích phải lưu riêng `principal`, `action`, `mandate`, `wallet`, `controller`, `scope`, `validity`, `evidence basis`. Chính sách tổ chức quyết định các cặp cần độc lập: thương mại–nghiệm thu–chi tiền; vận hành–approval–execution–case; committee members; governance so với bên giao dịch. Chưa có danh tính/mandate thật thì ghi UNKNOWN, không chỉ đổi tên role rồi gán VERIFIED. Nhiệm vụ này cập nhật tài liệu và mô hình; không tự chuyển quyền quản trị/testnet sang ví mới.

## 4. TimePolicy: đúng anchor, đúng biên

Ký hiệu `t0` = creation, `ta` = activation, `tp` = revision proposal, `td` = open dispute. Bốn trường đều là **duration theo giây / uint64**, không phải ngày lịch.

| Trường / clock | Công thức và ý nghĩa |
|---|---|
| `intentDeadline` | Timestamp riêng; chỉ được create khi `now < intentDeadline`. Không làm Atom đã tạo tự hết hạn. |
| `acceptanceWindow = a` | Với SELLER: `A = t0 + a`; seller accept/propose trước A. Không đo từ ngày email hoặc ngày ký giấy. |
| `reacceptanceWindow = r` | `R = min(tp+r, proposalDeadline)`; buyer reaccept trước R. Seller delegate không được rút ngắn r; seller Root có thể chọn proposal deadline sớm hơn. |
| `executionDuration = e` | `E = ta+e`; ta ở create nếu NONE, seller acceptOriginal hoặc buyer acceptRevision. E là lúc bắt đầu được mở dispute. |
| `challengeWindow = c` | `C = E+c`; root dispute trong `[E,C)`. Completion được phép trước C, kể cả trước E. |
| `negotiationWindow = n` | Thuộc ResolutionPolicy: `N = td+n`; không nằm trong bốn TimePolicy fields. |
| Award eligibility | `W = N+1.209.600 giây` = 14 ngày cố định. Không neo ở filing, attestation hoặc lần gọi advance. |
| Approval/session expiry | Các deadline riêng của chữ ký/session; không thay intentDeadline, C hay W. Budget period neo vào session.createdAt. |

Điều kiện số: `c>0` luôn luôn; `a>0` và `r>0` khi acceptance SELLER; `e=0` hợp lệ. Khi e=0 và dispute bật, dispute có thể mở ngay sau activation. Các cộng thời gian phải nằm trong uint64. Revision chỉ một vòng trước ACTIVE, đổi completionMode/e/c; không đổi giá, token, quantity, object, roots, config hoặc resolution policy; thời gian mới neo lại tại reaccept.

| State khi tới hạn | Có caller gọi timeout thì xảy ra |
|---|---|
| PENDING_ACCEPTANCE / PENDING_REACCEPTANCE | EXPIRED, refund về rootBuyer |
| ACTIVE, `now >= C` | RELEASE cho rootSeller sau phí; áp dụng cả ROOT_ONLY |
| DISPUTED, `now >= N` | Có thể advance case sang ARBITRATION; chưa release/refund/award |

Đồng hồ qua hạn không tự gửi transaction. `ROOT_ONLY` chỉ giới hạn đường confirm; **không chặn permissionless timeout release**. Hàng chưa giao mà buyer không mở dispute kịp vẫn có thể timeout release. Hợp đồng yêu cầu “chỉ trả sau certificate” không được mô tả là đã được Core bảo đảm bằng ROOT_ONLY.

Không có native `notBefore`, lịch tháng/ngày làm việc, ngày bắt đầu coverage, renewal notice, lịch payroll, inspection clock tính từ nhận hàng, pause/resume thời gian, hay extension của ACTIVE. Lưu các clock này riêng; ứng dụng kiểm gate và chỉ materialize khi semantics tương thích. Việc delay materialization thành payable sau determination có thể làm mất bảo đảm pre-funded escrow trong giai đoạn performance; phải ghi nhận trade-off đó, không gọi là tương đương toàn bộ hợp đồng ban đầu.

### Clock và quyền dispute

| Route | Signers | Caller | Cửa sổ |
|---|---|---|---|
| Buyer–seller | Hai Root | Bất kỳ submitter hợp lệ | Live case NEGOTIATION hoặc ARBITRATION; approval chưa hết validUntil |
| Sinera–buyer | Approval authority + buyer Root | Execution authority | `now < N` và approval chưa hết hạn |
| Sinera–seller | Approval authority + seller Root | Execution authority | `now < N` và approval chưa hết hạn |
| Award | Hai member khác địa chỉ | Bất kỳ submitter hợp lệ | `now >= W`, proof hợp lệ và chưa hết validUntil |

Filing/attestation là thủ tục riêng: runtime hiện không yêu cầu chúng làm điều kiện tiên quyết của award, và mốc 14 ngày không phải hard filing cutoff. Không có default award hoặc default refund khi hết 14 ngày. Case có thể chờ tiếp nếu chưa có consensus/award hợp lệ.

## 5. Mô hình 12 domain

Mỗi file JSON gồm principals, objects, candidateAtoms, đứng chờ bằng StandingIntent, quan hệ, evidence requirements, external authorities, business clocks, assumption/blocker và binding chain/config. Các quyền theo fact và action là node riêng; wallet/controller/mandate thực vẫn UNKNOWN.

| Domain | Ba đơn vị candidate | Clock / quyền cần giữ ngoài TimePolicy |
|---|---|---|
| [01 Product/procurement](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/01_product_procurement.json) | Lô A; lô B; khoản hoàn sau trả hàng | Procurement approval khác quality acceptance; ordered/received/accepted/paid khác nhau; POD không complete. |
| [02 API](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/02_api.json) | Usage window; overage; SLA credit | Meter operator khác bill approver; quota/rate limit và billing cutoff là application controls. |
| [03 Services/freelance](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/03_services.json) | Milestone 1; milestone 2; change order | Booking/not-before/review/sửa lỗi riêng; scope/giá mới cần authorize mới. |
| [04 Compute/cloud](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/04_compute.json) | Slot reservation; usage đã đo; credit | Capacity scheduler, meter và uptime authority riêng; ATP không khóa GPU hoặc đo GPU-hour. |
| [05 Construction](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/05_construction.json) | Certified milestone payable; retention release; variation | Engineer certificate, payment approval, defects/retention clock không gộp; không coi timeout là chứng nhận. |
| [06 Insurance](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/06_insurance.json) | Premium kỳ; approved claim payout; recovery | Coverage, notice, claims và payment authority riêng; chưa xác định claim amount thì đứng chờ. |
| [07 RWA](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/07_rwa.json) | Giá mua sau registry gate; coupon; redemption | Title registry, custody, eligibility, record date/maturity riêng; entitlement ATP không chứng minh title pháp lý. |
| [08 Subscription/SaaS](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/08_subscription_saas.json) | Kỳ n; kỳ n+1; proration/credit | Renewal/cancel notice và calendar period do ứng dụng kiểm; không tạo chuỗi kỳ vô hạn. |
| [09 MSA/SOW](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/09_msa_sow.json) | Hai SOW milestones; change order | MSA là khung authority/policy; dependency milestone không được Core tự kiểm. |
| [10 Framework/call-off](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/10_framework_calloff.json) | Call-off 1; call-off 2; recovery | Award, nhận hàng, chi tiền tách role; aggregate framework cap không tự được áp qua mọi session. |
| [11 Lease/rental](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/11_lease_rental.json) | Rent kỳ; approved deposit return; damages | Rent clock, inspection và damages authority riêng; generic escrow không faithful với default-refund deposit. |
| [12 Employment/confidentiality](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/models/12_employment_confidentiality.json) | Payroll/phí kỳ; reimbursement; contractor milestone | Timesheet/payroll authority khác legal status; NDA/continuous duties không có bounded finality như một escrow Atom. |

Phân tích chi tiết: [domain 01–06](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/domains-01-06.md), [domain 07–12 và form overlays](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/domains-07-12-and-forms.md).

`quantity=0` trong payment-only projection chỉ có nghĩa không dùng AssetRegistry; không được xóa commercial quantity còn thiếu. Nếu sử dụng ATP allocation thì cần explicit assetId, integer quantity, disposition, issuer/owner/balance đúng scope. ATP không native-custody RWA/NFT chỉ vì object được gọi là asset.

## 6. Các skill và form không phải loại Atom mới

| Skill / lớp | Đầu ra | Gate trước hành động thương mại |
|---|---|---|
| Market intelligence | Observation/estimate/forecast | Không biến benchmark thành approved price hoặc supplier capability |
| Counterparty research | Profile/capability/risk findings | Identity, capability và representation authority kiểm riêng |
| Sourcing strategy | Candidate evaluation/shortlist/scenario | Award và RFx issuance cần authority riêng |
| Negotiation planner | Plan/term swap/counteroffer draft/simulation | Simulation không là vendor intent; draft không được gửi tự động |
| Commercial offer analyzer | Normalized terms/deviations/comparison | Analyze không là accept/reject/amend |
| Procurement optimizer | Candidate allocation | Allocation không là PO, tồn kho hoặc reserved capacity |
| Sales planning | Candidate sales/price/pipeline scenarios | Forecast không là revenue, price approval hay available-to-promise |
| B2B engagement | Communication draft | Send/representation/commitment authority không phát sinh từ draft |
| Logistics observer | OperationalObservation | Occurrence time, ingest time và contractual clock tách riêng; event không là lifecycle state |
| Supply risk analytics | Signal/score/scenario | Score không là loss probability, exclusion hay dispute decision |
| Dispute assurance | Evidence/finding package | Resolver decision cần đúng authority, rồi Core kiểm và Engine thực thi |
| Atomizer | Candidate graph | MATERIALIZABLE không là EXECUTED |
| Form planner | Candidate form/field/policy handoff | Form ACTIVE không là Atom ACTIVE; UI submit không tạo mandate |
| Shared / conformance | Schema/invariants/static suite | Không cấp quyền; fixture PASS không chứng minh runtime hoặc business facts |

Form profiles gồm PRODUCT_CATALOG, SERVICE_OFFER, FREELANCE_OFFER, SUPPLY_REQUEST, OTC_PRODUCT, ORDER_TO_CASH và CUSTOM. Chúng là lớp nhập liệu/policy. OTC_PRODUCT là nhóm sản phẩm cần kiểm soát thông tin liên quan; không đồng nhất với order-to-cash hoặc mặc định một giao dịch tài chính OTC. Các nhãn `PENDING_ATP` giữ lại chỉ cho capability tích hợp nghiệp vụ chưa có, không còn diễn đạt rằng Core 2.4 chưa được deploy.

## 7. Phí và số tiền được nhận

Đã bổ sung monetary terms riêng cho **approved net payable**, **escrow gross**, token/base units, fee bearer/allocation, actual fee quote và policy khi settlement không trả hết nghĩa vụ. Không lấy approved net payable làm gross mặc định.

Normal release: SIN 150bps, stablecoin 250bps trên sellerGross. Dispute buyer–seller: 500bps trên toàn escrow; các dispute route khác: 1500bps trên toàn escrow. Với gross 100 stable units, release thông thường trả seller 97,5; bilateral dispute release trả 95; mixed/award release trả 85. Đây là ví dụ phép tính, không phải amount được phê duyệt. Phí dispute thay nhánh normal fee, không cộng thêm normal fee vào các tỷ lệ trên.

Amount phải tính bằng integer base units và đúng rounding của Engine. Nếu nghĩa vụ yêu cầu người nhận có đủ một net amount, gross-up/fee allocation cần approval riêng và quote theo route; không tự tăng escrow từ AI. Protocol REFUND sau dispute cũng có thể trả ít hơn gross vì dispute fee. [SettlementEngine](C:/Sinera/ATP/src/settlement/SettlementEngine.sol:135), [FeePolicy](C:/Sinera/ATP/src/settlement/SettlementFeePolicy.sol:18).

## 8. Tài liệu đã chỉnh và kiểm tra

Tài liệu active trong **13 skill packages + shared + conformance** được pin ATP 2.4.0 và trỏ đến binding quyền/clock hiện tại; tổng cộng **82 file được sửa/thêm**, gồm checksum manifests. Atomizer có ATP pin rõ ràng; 12 domain references có runtime notes; tên module dispute active được cập nhật theo ArbitrationCaseManager / ArbitrationAwardAuthority / AtomCore / SettlementEngine. Shared và form/sales phân biệt deployed Core với capability nghiệp vụ chưa tích hợp.

Các package giữ version upstream để nhận biết lineage, đồng thời có `documentRevision=atp-2.4-testnet-20261008` và `releaseState=UNRELEASED_LOCAL_REVISION`. Hash mới và path xác định artifact local đã chỉnh; không coi đây là bản upstream byte-identical hay release đã publish. SHA256SUMS được cập nhật theo bytes mới.

Đã giữ bản gốc trong [source-before-update.zip](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/source-before-update.zip). [documentation-update.json](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/documentation-update.json) liệt kê path/hash trước–sau; [documentation-changes.diff](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/documentation-changes.diff) cho phép xem từng thay đổi.

Historical conformance baseline 14/08/2026, registry và proposal canonicalization được giữ lại. Tạo [current local report](C:/Sinera/SINERA-DOC/Skill/caem-cross-skill-conformance/reports/local-atp-2.4-report.json) riêng: warning thiếu ATP pin đã được khắc phục cho local atomizer; **canonical root của supply-risk trên nguồn remote vẫn chưa được xác định**. Vì thế conformance release status vẫn BLOCKED, dù kiểm tra static đạt. Không suy quyền chọn canonical root chỉ từ đường dẫn user cung cấp.

| Kiểm tra | Kết quả / giới hạn |
|---|---|
| Static package validators | 15/15 trước sửa và 15/15 sau sửa; [static-validation-after.json](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/static-validation-after.json). Các script kiểm schema/fixture declarations, không chạy nghiệp vụ thực. |
| CAEM IR schema | 12/12 model; source refs, actor direction, authority gates, fee fields và unknown clocks được kiểm riêng. |
| Synthetic testnet probes | 12/12 validation + Core creation simulation; mỗi ID vẫn consumedIntent=false sau simulation. |
| Negative runtime probes | 17/17 đúng error selector: gross0, refund redirect, payer sai, zero/overflow clock, quantity không asset, hash/expiry/signature/authority/resolution sai. |
| Pause/code/controller snapshot | 27/27 checks; Core không pause; 16 runtime hashes khớp; ba authority wallets cùng owner. |
| Commercial materialization | 36/36 candidate tiếp tục BLOCKED vì facts/mandates/terms chưa có; không gửi transaction. |
| Model authority/amount gates | [model-checks.json](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/model-checks.json): 36/36 trường hợp thiếu dữ liệu bị chặn; chỉ sửa status sang MATERIALIZABLE và xóa blocker vẫn không vượt được precondition gate. |

Toàn bộ kết quả có phạm vi riêng: schema pass, conformance fixture pass, runtime simulation pass và quyết định thương mại được authorize không thay thế lẫn nhau.

## 9. Những phần chưa thể mô tả là ATP đã hỗ trợ đầy đủ

- Release bắt buộc sau certificate, early dispute trước E, hoặc default-refund deposit: hiện không có semantics tương ứng trong generic ACTIVE Atom.
- Calendar/not-before, renewal, notice, metering, physical delivery, legal title/coverage/employment status: cần application/authority bên ngoài.
- Cross-Atom atomic group, native DvP nhiều leg, global cap liên mọi session: không được bảo đảm chỉ bằng graph CAEM hoặc policy hash.
- Operational separation của authority: testnet đang dùng shared controller; sửa tài liệu không thay đổi điều này.

Các gap đã được biểu diễn trong candidate blockers và binding. Không chỉnh source Solidity, không thay deployment, không pause Atom trong nhiệm vụ tài liệu/mô hình này.
