# Kế hoạch triển khai riêng cho Sinera App — Root EOA và Agent EIP-7702

Ngày: 28/09/2026. **Đã được người dùng cho phép sửa code App; đang triển khai đợt nền tảng.**

Chỉ đạo mới nhất “tiến hành tiếp theo kế hoạch, bắt đầu fix app” thay thế giới hạn chỉ lập
kế hoạch trước đó. Code được sửa trong `C:/Sinera/Sinera App`; tài liệu ATP này vẫn lưu local,
không đưa lên GitHub ATP. Đợt đầu giữ SDK Privy 3.39.0, chưa thực hiện migration production,
tạo ví live, cấp signer hoặc gửi giao dịch. Chi tiết phần đã triển khai và kiểm thử tại
[bàn giao App](../../Sinera%20App/docs/backend/AGENT_WALLET_IMPLEMENTATION_2026-09-28.md).

Đọc cùng [đặc tả tích hợp](ATP_AGENT7702_APP_INTEGRATION_VI.md),
[ma trận kiểm thử](ATP_AGENT7702_TEST_PLAN_VI.md) và [kế hoạch chung](ATP_EIP7702_UPGRADE_PLAN_VI.md).
Tài liệu này quy định thứ tự công việc và điều kiện bàn giao App; đặc tả tích hợp giữ chi tiết hành vi.

## 1. Kết quả cần đạt

Người dùng có Root embedded EOA, nạp USDT/USDC vào Root qua MoonPay. Người dùng cấp quyền và
phân bổ vốn một lần theo phạm vi lựa chọn; Agent riêng sử dụng EIP-7702 để mua và chấp nhận
bán bằng gas do App tài trợ. Root vẫn do người dùng ký; Gas Station cấp native cho thao tác
Root. Không bắt người dùng mua hoặc quản lý BNB/ETH.

- Privy ký/gửi từ ví theo quyền; payer ATP là Root hoặc SessionExecutor.
- ATP giữ v2.4.0, ABI/domain và Solidity 0.8.24/Cancun hiện có.
- Buyer: A → E → Core; `session.delegate=payer=E`, `operator=A`, refund về R.
- Seller: A → Core; `session.delegate=A`; mặc định bit `SELL_ACCEPT_ORIGINAL=2`.
  Revision bit4 phải được cấp riêng; không bao gồm cancel/dispute/issuance.
- Binding theo Root, chain, token, role. Một A có thể điều phối nhiều binding, không dùng
  session/token của chain khác; A không phải R. Root không có additional signer hoặc code.
- Hiển thị USD quy ước theo từng chain, chi tiết USDT/USDC. Không tự swap/bridge, không gộp
  nhiều token để trả một Atom; tiền trong Root chưa phải tiền Executor được phép chi.
- Hạn mức doanh số/số lượng bán là tùy chọn; mặc định không giới hạn. Pause, quyền session,
  giá sàn, tồn kho và ngân sách gas vẫn độc lập với hạn mức bán.

## 2. Hiện trạng khi lập kế hoạch, trước đợt triển khai đầu

Bảng này giữ baseline để đối chiếu. Sau chỉ đạo sửa App, repository funding PostgreSQL,
capability read model, TimePolicy/stablecoin helpers và cầu nối ví headless đã được bổ sung;
xem bàn giao App để phân biệt code đã có với luồng runtime còn thiếu.

| Vị trí trong App | Hiện trạng | Công việc cần làm sau khi được duyệt |
|---|---|---|
| `Frontend/sinera-app/src/services/auth-flow.tsx` | `createOnLogin` đang off | Onboarding có ví Root, reconcile ownership và chống tạo trùng |
| `Frontend/sinera-app/src/services/balance.ts` | Fixture/null; network family và symbol còn là identity | Đọc raw balances theo chain/address/wallet; snapshot nhất quán |
| `Frontend/sinera-app/src/features/balance/balance-actions.ts` | Deposit, create wallet và allocation còn preview | Nối luồng thật qua API có trạng thái pending/unknown/finalized |
| `supabase/functions/server/sinera-funding-repository.ts` | Port và repository in-memory | Repository bền vững, provider launch đã pin, không fallback memory |
| `supabase/functions/server/sinera-v1.ts` và `sinera-runtime-dependencies.ts` | Funding từ chối khi thiếu dependency | Nối runtime sau khi adapter, cấu hình và tests đạt |
| `sinera-atp-readiness.ts`, `sinera-account-settings-routes.ts` | Đọc deployment; activation vẫn bị khóa | Readiness từng capability, tách facts triển khai khỏi quyền thực thi |
| CAEM atomizer trong `docs/skills/01_Skills/caem-atomizer` | Pin2.1/runtimeVerified=false | Adapter/schema/vectors v2.4; không chỉ đổi version label |

Working tree App đang có nhiều thay đổi từ trước. Khi tiếp tục triển khai phải chụp status/diff,
phân định file đang có công việc, giữ nguyên thay đổi của người dùng; không reset hoặc stage toàn bộ repo.
Baseline unit tests đọc được trong lượt này: **53 files / 945 tests pass**. Đây là baseline hiện có,
không phải bằng chứng các tính năng trong kế hoạch này đã được triển khai.

## 3. Thứ tự triển khai và đầu ra nghiệm thu

| Gói | Phụ thuộc | Đầu ra cụ thể | Điều kiện hoàn tất |
|---|---|---|---|
| APP-00 — Pin môi trường | Duyệt triển khai App | Manifest từng chain: ATP/config/runtime hash, token address/decimals, finality/freshness/history margin, SDK, provider routes, signer/delegate policy | Không dùng placeholder hoặc ticker làm token identity; thiếu cấu hình khóa đúng capability |
| APP-01 — TimePolicy v2.4 | APP-00 | Adapter thuần + provenance, schema và vectors; kiểm uint64/horizon/session/revision | TIME-01…26 có đối chiếu oracle Solidity; advisory PASS không cấp quyền |
| APP-02 — Ví và quyền | APP-00 | Onboarding R riêng A, setup draft người dùng ký, bindings mỗi token/role; capability matrix | AUTH-01…13; R không có service signer/code; expiry/revoke đọc lại trước ký |
| APP-03 — Nạp và số dư | APP-00, APP-02 | Funding repository/launch/webhook reconcile; balances theo address, USD_PAR; liquidity reservations | PAY cases về on-ramp, payer, raw precision, pending, single-token và chống đếm trùng |
| APP-04 — Gas và submission | APP-02 | Privy RPC adapter cho A, Gas Station G→R, durable outbox, coordinator A/R/G riêng | GAS-01…17; cấp gas không cấp quyền; UNKNOWN giữ reservation, không gửi lại mù |
| APP-05 — Mua | APP-01…04 | Worker A→E.executeCreate, intent/salt ổn định, Core/Vault receipt reconciliation | BUY-01…06 và PAY liên quan; payer=E/refund=R, inner failure không báo đã thanh toán |
| APP-06 — Ledger và bán | APP-01…04 | Policy tùy chọn + canonical index + atomic quota/outbox; worker A→Core | SELL-01…12, CAP-01…24, LED-01…30; race/reorg/W/history/pause đạt |
| APP-07 — UI và API | Read models APP-02…06 | Balance, checkout, setup Agent, cài đặt bán và operation status | USD + tên chain; không fake thành công; đơn đủ quyền không hỏi lại từng giao dịch |
| APP-08 — Canary | APP-05…07, regression ATP | Testnet ví mới 0 native, failure injection, reconciliation, security review | Release gates G0…G7 có evidence tương ứng; mainnet là đợt release riêng |

APP-01 và thiết kế schema có thể chuẩn bị song song APP-02; không bật worker trước khi durable
reservation/index/outbox sẵn sàng. Giữ activation khóa trong từng gói chưa đủ điều kiện; không
bật một flag tổng chỉ vì deployment tồn tại hoặc ví là EVM.

Phụ thuộc giữa các gói là thứ tự xây dựng, không phải mọi giao dịch cần mọi provider online.
Executor đã có đủ token và session hợp lệ vẫn có thể mua khi MoonPay/Root Gas Station hoặc API
hiển thị balance đang lỗi, miễn canonical payer balance, signer/sponsor, simulation và đối soát
đều đạt. Transfer/Swap/Bridge/Accounts API không là điều kiện cho đường ATP wallet RPC này.

## 4. Thiết kế module, API và ranh giới quyền

Tên module dưới đây là thiết kế đích. Đợt đầu đã có TimePolicy, stablecoin và capability
read model; các adapter thực thi/quota/worker còn lại chưa được nghiệm thu runtime:

- `sinera-agent-time-policy.ts`: parse uint64 chính xác; resolve từ nguồn thương mại đã được
  cấp quyền; validate creation/session/revision/activation. Kết quả chỉ xác nhận time policy,
  không xác nhận toàn bộ intent hoặc quyền ký.
- `sinera-stablecoin.ts`: allowlist chain/address/decimals; USD_PAR scale18; số dư theo payer,
  exact-token offer selection trước hashing. Không nhận market rate làm quota.
- `sinera-agent-capabilities.ts`: EVM RPC, balances, on-ramp, sponsor, gas grant, ATP binding,
  canonical index và authorization là các capability độc lập có evidence/expiry/reason.
- `sinera-agent-wallet-rpc.ts`: dựng request hạn chế và adapter provider được inject. Agent
  chỉ gọi Executor/Core đã pin; Root RPC explicit `sponsor=false` qua user authorization.
  Không cho Agent arbitrary calldata, Root signer hoặc Wallet Actions ngoài phạm vi.
- Seller policy/ledger, liquidity reservations, operation outbox, canonical index và Gas Station
  có ports riêng. Adapter database/provider chỉ được nối tại composition root hiện có.

Đọc facts App không tạo ví, tạo session hay mở thanh toán như một side effect. API key chỉ đọc
không được trở thành quyền Agent/Root. Client/model không cấp `activeAt`, watermark, spend history,
địa chỉ gas recipient, decimals hoặc kết luận xác minh quyền.

API dự kiến:

| Route | Quyền và điều kiện |
|---|---|
| `GET /me/ai-wallet` | Authenticated owner, no-store, đọc readiness/binding; không expose secrets |
| `POST /me/agent/setup-drafts` | Dựng các bước Root cần ký; không tự cấp quyền on-chain |
| `GET/PUT /me/agent/seller-policy` | Ownership + expectedVersion; thay cap không thay ATP session |
| `POST /agent/buy-occurrences` | Stable occurrence/salt, server dựng intent/calldata, kiểm session/funds |
| `POST /agent/sell-occurrences` | Atom identity + action; economics đọc từ canonical ATP |
| `GET /agent/operations/{id}` | Chỉ owner đọc operation của mình; UNKNOWN khác FAILED |
| `POST /me/root-gas-grants` | actionDraftId đã kiểm chứng; server resolve R/chain/value trong budget |

Các route `/agent/*` phải xác thực coordinator/service principal có scope riêng, hoặc nhận lệnh từ
owner đã xác thực rồi chuyển qua coordinator. Backend resolve owner R/A/E/session/token từ binding
đã xác minh; caller không tự chọn ví/khoá ký của tài khoản khác. API key chỉ đọc hoặc nội dung model
được người dùng xem/chấp nhận không tự trở thành quyền giao dịch.

Pin wire contract của Privy trong APP-00: Agent `eth_sendTransaction`, `chain_type=ethereum`,
`caip2=eip155:<chainId>`, `sponsor=true`, `from=A`, `value=0`, `to=E/Core` đúng action.
Lưu request/reference và idempotency key bền vững trước submit theo hợp đồng SDK/API đã pin.
Response có UserOperation nhưng chưa có transaction hash là pending, không phải thất bại để tạo
giao dịch mới; kết quả không rõ giữ attempt/hold tới reconcile. Root request do user ký vẫn explicit
`sponsor=false`, không dùng đường này để tự nâng Root hoặc cấp backend Root signer.

Mọi write cần idempotency bền vững; cùng key khác payload trả conflict. Provider timeout không
chứng minh chưa broadcast. Query/read không được sửa placement, tự tạo account hoặc quyền.

## 5. Schema và tính nguyên tử cần triển khai

Tạo migration mới bằng Supabase CLI khi bước App được duyệt; không sửa lịch sử migration đã áp dụng.
Thử trên PostgreSQL cô lập trước, không chạy migration trực tiếp vào production trong bước code.

| Nhóm lưu trữ | Identity/invariant |
|---|---|
| Agent binding | Root + chain + token + role; session/executor/operator/signer policy + evidence version |
| Seller policy | Root + chain, expectedVersion; W=86400/259200/604800; gross null, quantity[] mặc định |
| Managed sale | Unique chain/Core/Atom, provenance từ admission đầu; raw token, decimals, basis, quantity/unit |
| Quota holds/history | ALL live H qua mọi version; firstACTIVE canonical C; không TTL-release UNKNOWN |
| Canonical watermark | Fully indexed finalized blockNumber/hash/timestamp/indexVersion; historyFrom và freeze reason |
| Liquidity holds | Chain/payer/token + operationId; độc lập Seller quota; atomic retirement cùng balance debit |
| Outbox/attempts | Stable execution identity/payload hash; fencing, lease, nonce và provider/tx references |
| Gas grants | G riêng; Root action draft, ngân sách đã reserve, transfer receipt và reconciliation |

Reserve gross và quantity với cập nhật outbox trong cùng transaction/lock order. Policy edits,
admission, H→C và watermark publication phải quan sát một snapshot thống nhất. Không dùng mutex
trong một process làm chứng minh chống race giữa nhiều workers. Functions có least privilege/RLS;
không cho anon/authenticated trực tiếp ghi ledger hoặc truyền userId giả để thao tác tài khoản khác.

Gross tính chung token: `usdParRaw = tokenRaw × 10^(18-decimals)` với decimals0…18, kết quả
không vượt uint256. Tại t của watermark: `C(t,W)+ALL live H+new<=cap`; C gồm firstACTIVE trong
`(t−W,t]`. Không có cap thì vẫn ghi ledger. Cap quantity theo Root/chain/object/unit, không theo token.

Tăng W hoặc bật cap cần history đầy đủ; giữ raw history ít nhất7 ngày cộng margin theo chain.
Giữ live holds và provenance tới hết lifecycle. Refund sau ACTIVE không hoàn quota ngay. Root
accept/Buyer reaccept một Atom đã quản lý vẫn tính C đúng một lần; đơn ngoài chưa từng admission
báo cáo riêng. Siết cap giữ snapshot cho H, nhưng pause/revoke/tắt revision vẫn chặn chữ ký chưa cấp.

Reorg sâu đóng admission/signing scope liên quan; khôi phục H cho kết quả chưa rõ, rebuild canonical
history và dedup trước resume. Không xóa usage hoặc lấy backend/client clock để làm quota hết hạn.
Migration cap theo token cũ sang cap USD cần lựa chọn policy rõ ràng và bảo tồn toàn bộ C/H.

## 6. TimePolicy và tiền không được đơn giản hóa sai

Bốn duration uint64 dùng giây: acceptance từ creation; reacceptance từ proposal có proposalDeadline;
execution từ ACTIVE; challenge từ executionDeadline. SELLER cần accept/reaccept>0, mọi mode
challenge>0, execution=0 hợp lệ khi session cho phép. Delegated proposal phải giữ đủ cửa sổ tại
block inclusion, không chỉ tại lúc preflight. Intent/session/proof expiry là timestamp riêng.

Adapter kiểm lifecycle horizon gồm resolution negotiation và thêm14 ngày khi EITHER_ROOT;
activation/revision kiểm lại. Source resolver phải đối chiếu nguồn/version/hash với commercial
policy đã cấp, không tin `sourceBindings=true` do model gửi. Absolute due date/business days không
tự thành elapsed seconds. Session periodSeconds vẫn là fixed bucket, không phải rolling seller cap.

Preflight quyền/thời gian đọc canonical execution state/block/session mới nhất phù hợp cho gửi
giao dịch, không dùng finalized watermark của quota hoặc giờ database để quyết định session còn
sống. Session epoch/rootEpoch là uint256; duration/deadline là uint64. Đọc lại code của cả Buyer Root
và Seller Root trên chain đích trước Agent buy; nếu một Root có code, đường tự động MVP trả
`ROOT_PROOF_REQUIRED` và không ký, thay vì suy proof từ code của Agent hoặc từ kiểm tra Root trước đó.

MoonPay completed chỉ là bằng chứng provider; nạp đủ cần đúng chain/token/Root và finality.
Core AtomCreated + Vault escrow record đúng payer/token/amount mới xác nhận escrow. Pending seller
acceptance đã escrow chưa là ACTIVE/settled. Refund về Root cần người dùng phân bổ lại vốn cho E.

Coordinator A dùng chung cho mua/bán theo(chain,A). Root cần coordinator riêng và dependency lock
cho toàn chuỗi approve0 nếu cần → approve → create/reconcile theo token/Vault; chỉ serialize từng
RPC vẫn gây hai checkout ghi đè allowance. G có nonce/budget riêng. Giao dịch ngoài App buộc đọc lại
nonce/allowance; không hứa khóa được ví người dùng hoặc thu hồi chữ ký đã cấp bằng cách pause App.

## 7. Test và bằng chứng bàn giao App

Giữ toàn bộ158 case IDs của [test plan](ATP_AGENT7702_TEST_PLAN_VI.md) làm ma trận yêu cầu;
không đánh dấu pass từ một unit test có tên tương tự nếu chưa kiểm đủ assertion.

1. Unit/property: exact amounts, chain/token identity, optional caps, timing boundaries, authority
   source resolution, capability failure, unknown submission, no Root server signer.
2. Database thật: hai worker reserve đồng thời USDT/USDC; quantity race; policy/version đổi giữa
   read/write; H→C cùng watermark; lease fencing; RLS/cross-user; crash/restart, reorg/history migration.
3. Provider contract tests: request shape, explicit token/chain/recipient, authorization headers,
   idempotency và error redaction; không coi mocks là SDK/vendor runtime verification.
4. ATP integration: đúng caller E/A, payer/refund, quyền bán, revision và expiry. 7702 thật cần
   transaction/runtime phù hợp; `vm.etch` hoặc EOA prank không thay bằng chứng này.
5. Canary: R/A mới 0 native, stablecoin đúng địa chỉ, Root grant, Agent sponsored buy/sell,
   inner revert, outage/unknown/revoke và receipt reconciliation; snapshot code R trước/sau vẫn rỗng.
6. UI: dark/light, keyboard, mobile320, không hiển thị preview balances như tiền thật; số USD
   quy ước có tên chain và token detail; không giới hạn là lựa chọn rõ; thông báo hết cap không tự hủy đơn.

Chạy baseline/no-effect/secret checks, Deno typecheck và Vitest theo scripts repo. Khi có UI changes,
chạy verify/typecheck/lint/build/test frontend và kiểm browser theo AGENTS.md hiện tại. Sửa có phạm vi;
không đổi vendor/pinned UI hoặc dùng float money để vượt qua kiểm tra.

Báo cáo bàn giao phải chỉ rõ: commit/source versions; lệnh và kết quả; chain/deployment/token;
evidence nào là mock/local/provider/testnet; remaining gates. Không có live proof thì activation
giữ khóa, báo dependency thiếu đúng lý do; không biến status `deployed` thành `canActivate=true`.

## 8. Review kế hoạch riêng

- Phạm vi App đã chuyển sang triển khai theo chỉ đạo mới nhất; nhánh kiểm thử ATP độc lập.
  Chỉ các module và checks ghi trong bàn giao App mới có bằng chứng triển khai.
- Thứ tự ưu tiên giải quyết durable state trước worker; UI dùng read model thay vì quyết định quyền.
- Không cần nâng contract ATP để có quyền Seller đã chọn; tích hợp App và dịch vụ gas mới là phần còn thiếu.
- Các pin chưa kiểm chứng phải hoàn tất APP-00; không bịa token address, signer policy, provider route
  hoặc ngưỡng finality. Mainnet/fiat route/billing và 7702 thật vẫn là gate riêng, chưa có bằng chứng pass.
- Review chéo độc lập đã kiểm đủ158 IDs và các ranh giới payer/quota/time. Đã bổ sung capability theo
  từng action, xác thực route Agent, kiểm cả hai Root, wire pending UserOperation và tách execution
  preflight khỏi watermark quota. Đây là review kế hoạch, không phải nghiệm thu implementation App.

Nguồn đối chiếu: [Privy EVM RPC](https://docs.privy.io/wallets/using-wallets/ethereum/send-a-transaction),
[Privy gas](https://docs.privy.io/wallets/gas-and-asset-management/gas/overview),
[Privy balance](https://docs.privy.io/wallets/gas-and-asset-management/assets/fetch-balance),
[MoonPay on-ramp](https://dev.moonpay.com/widget/on-ramp/overview),
[Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security).
