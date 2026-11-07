# Kế hoạch Sinera: Root embedded EOA + Agent EIP-7702

Ngày: 28/09/2026. Trạng thái: **full local regression ATP đạt 367/367; App bắt đầu triển khai đợt nền tảng**.
Baseline ATP: `48eb785a960ec0332e9c15f90b3960a1b66903c4`, protocol/domain `2.4.0`.
Người dùng đã thay giới hạn App chỉ lập kế hoạch bằng chỉ đạo “bắt đầu fix app”.
Phạm vi hiện tại: giữ kết quả kiểm thử ATP và triển khai App theo kế hoạch riêng; không sửa contract/ABI,
không gửi giao dịch hoặc bật billing. Tài liệu lưu local, vẫn bị Git ignore; không thay yêu cầu GitHub chỉ có code và README.
Xem [kế hoạch App riêng](SINERA_APP_AGENT7702_IMPLEMENTATION_PLAN_VI.md) và bàn giao trong repo App.

Tài liệu này **thay thế hướng nâng Root/batch checkout** của bản cùng tên trước đó.
Root giữ EOA; chỉ ví Agent riêng được nâng 7702. Không tự đổi ví đang có tiền.
Bản cập nhật này thống nhất Privy là lớp thực thi thanh toán EVM và bổ sung USD gộp theo chain;
không đồng nhất ví của người dùng với tài sản hoặc vai trò payer của nhà cung cấp.

## 1. Quyết định kiến trúc

- Người dùng chỉ nạp USDT/USDC đúng chain/token được chấp nhận. MoonPay nạp Root.
- Privy tạo Root embedded EOA khi onboarding và ký/gửi giao dịch thanh toán theo quyền ví.
  Chủ Root tự chấp thuận hành động Root; worker sử dụng signer được cấp trên Agent.
- Tạo thêm embedded wallet riêng cho Agent; nâng địa chỉ Agent bằng EIP-7702 theo từng chain.
- Privy App pays sponsorship trả phí Agent từ ngân sách App. Sinera Gas Station dùng ví treasury
  riêng qua Privy, cấp native coin cho Root khi cần; không lấy tiền hàng làm quỹ gas.
- Giữ ATP v2.4: contract, ABI, domain, payer/refund và quyền tranh chấp không đổi.
- Agent mua qua SessionExecutor; bán qua Seller session riêng, mặc định chỉ chấp nhận đơn gốc.
  Binding buyer executor/session và Seller session theo từng chain/token; cùng Agent điều phối.
- UI gộp USDT/USDC thành USD quy ước trên từng chain, có chi tiết token; không gộp khả năng chi của nhiều chain.
- Hạn mức bán theo cửa sổ trượt tùy chọn, mặc định **không giới hạn**. Không tự đặt trần doanh số/số lượng.
- Bỏ cap bán không bỏ giá sàn, scope session, expiry/revoke, tồn kho hoặc ngân sách gas.

Mục tiêu: không bắt người dùng mua/quản lý native coin. Không cam kết Root luôn có 0 native,
checkout một chữ ký, sponsor không bao giờ lỗi hoặc mọi chain/token tự được hỗ trợ.

## 2. Bộ tài liệu để kiểm tra

| Tài liệu | Nội dung |
|---|---|
| [Kế hoạch này](ATP_EIP7702_UPGRADE_PLAN_VI.md) | Quyết định, phạm vi và các bước nghiệm thu |
| [Test plan](ATP_AGENT7702_TEST_PLAN_VI.md) | Test IDs, expected results và bằng chứng |
| [Tích hợp App](ATP_AGENT7702_APP_INTEGRATION_VI.md) | Binding ví/session, DTO dự kiến, worker, quota và gas |
| [Review kế hoạch](ATP_AGENT7702_PLAN_REVIEW_VI.md) | Phát hiện, sửa đổi, giới hạn chưa kiểm chứng runtime |
| [Kế hoạch triển khai App riêng](SINERA_APP_AGENT7702_IMPLEMENTATION_PLAN_VI.md) | Các gói APP-00…08; chỉ kế hoạch, chưa sửa App |
| [Tiến độ triển khai](ATP_AGENT7702_IMPLEMENTATION_STATUS_VI.md) | Thay đổi và bằng chứng kiểm thử thực tế của nhánh ATP |

Tài liệu người dùng cung cấp là nguồn tham chiếu, không tự cấp quyền triển khai hoặc ký.

## 3. Vai trò và caller bắt buộc

Ký hiệu: R = Root, A = Agent, E = SessionExecutor, G = treasury Gas Station.
R khác A và E; A không bao giờ là Root. Root candidate phải không có additional signer,
kể cả signer của bên khác; không chỉ kiểm tra tên signer của Sinera. Không gắn service signer vào R.

| Luồng | Binding và caller | Tiền hàng | Gas |
|---|---|---|---|
| Người dùng mua trực tiếp | R gọi Core; rootBuyer=payer=refundBeneficiary=R | R | G cấp phần native thiếu |
| Agent mua | buyer session.delegate=E; A gọi E; E gọi Core; payer=E, refund=R | E do R phân bổ | Privy sponsor A |
| Agent chấp nhận bán | seller session.root=R, delegate=A; A gọi Core | Không cần vốn mua ở A | Privy sponsor A |
| Agent đề xuất revision | Seller session có bit revision được cấp rõ | Không chi token | Privy sponsor A |
| Root setup/revoke/funding/reclaim, Seller action hoặc dispute | Người dùng ký từ R | Theo thao tác | G cấp native cho R |

```mermaid
flowchart LR
  M[MoonPay] -->|Stablecoin| R[Root embedded EOA]
  P[Privy ky va gui giao dich] -.->|User chap thuan| R
  P -.->|Signer da duoc cap quyen| A[Agent embedded 7702]
  G[Quy gas Sinera qua Privy] -->|Native cho thao tac Root| R
  R -->|Phân bổ vốn mua| E[SessionExecutor]
  PM[Privy paymaster] -.->|Gas tu ngan sach App| A
  R -->|User checkout| C[ATP Core va Vault]
  A -->|Mua executeCreate| E
  E -->|Payer va buyer delegate| C
  A -->|Bán Seller session riêng| C
```

Cùng A có thể làm buyer operator và seller delegate; binding theo vai trò + chain + token phải riêng.
Mỗi buyer executor chỉ gắn một token/session: E_USDT và E_USDC riêng khi bật cả hai.
Seller session cũng pin settlementToken; không dùng session USDT cho đơn USDC.
Mua/bán dùng chung hàng đợi nonce theo (chainId,A). Backend điều phối giao dịch App,
nhưng chủ ví vẫn có thể gửi bên ngoài; phải phát hiện xung đột nonce.
Thao tác Root dùng coordinator riêng theo (chainId,R). Human checkout phải giữ thứ tự
approve0 nếu cần → approve → create/reconcile cho cùng token/Vault, tránh hai tab ghi đè allowance.
Liquidity holds không thay điều phối nonce/allowance; giao dịch ngoài App phải được phát hiện và đọc lại.

## 3A. Privy thực hiện thanh toán, ATP xác nhận escrow

“Thanh toán qua Privy” nghĩa là Sinera dựng yêu cầu đã kiểm chứng rồi Privy ký/gửi từ đúng ví
theo quyền đã cấp. **Payer kinh tế/on-chain vẫn là R hoặc E**, không phải Privy hay paymaster.
MoonPay xử lý mua crypto để nạp Root. Hỗ trợ EVM không tự chứng minh mọi token, route hoặc gas mode.

| Bước | Luồng và bằng chứng phải có |
|---|---|
| Nạp tiền | MoonPay → token đúng chain/address vào R; backend pin destination/token/chain; callback provider chưa đủ, đối soát receipt/balance/finality |
| Người dùng mua trực tiếp | App dựng ATP intent → Privy của R xin user authorization → approve Vault nếu cần → R gọi Core.createAndEscrow; payer=R |
| Cấp vốn Agent | Root đã cấp session/E hợp lệ; người dùng ký chuyển đúng token R→E qua Privy; xác nhận vốn tại E |
| Agent mua | Worker chọn binding đã được cấp và đủ vốn → Privy signer của A gửi sponsored executeCreate → E gọi Core → Vault kéo token từ E |
| Agent bán | Privy signer của A gửi acceptOriginalWithSession đúng seller session/token; vốn Buyer đã escrow, không yêu cầu A có tiền hàng |
| Xác nhận thanh toán | Core đã tạo Atom + Vault escrow đúng atom/token/amount/payer trên canonical chain; provider success hoặc ERC20 transfer riêng không thay bằng chứng này |

Không dùng Transfer API gửi thẳng token tới Core/Vault/Seller làm checkout ATP.
Vault chỉ tạo escrow qua Core và pull đúng payer trong transaction; chuyển token trước không tạo đơn
hoặc tiền ký quỹ có thể dùng lại. Đơn SELLER đã escrow có thể còn chờ accept, chưa ACTIVE/settled.

**Ma trận khả năng độc lập:** Privy wallet EVM/RPC; wallet balance; sponsorship; Wallet Actions
transfer/swap/bridge; MoonPay route; ATP deployment/session. Tài liệu Privy xác nhận ví hỗ trợ
EVM và RPC, wallet-balance hỗ trợ bsc/bsc_testnet, App-pays hỗ trợ BSC/testnet. Danh sách Transfer API
không có BSC tại lúc đối chiếu; điều đó chỉ giới hạn tiện ích Transfer/bridge đã công bố,
**không chặn việc gửi calldata ATP qua Privy EVM RPC**. Kiểm chứng runtime riêng từng capability.

MVP dùng embedded wallets + Privy wallet RPC/balance API; không cần chuyển sang gated Accounts API.
Gộp số dư ở App. Capability quote/bridge chưa chứng minh thì không hứa chuyển đổi tự động.
Wallet Actions có policy method riêng, không thừa hưởng RPC allowlist: tắt/deny các action không dùng;
Root dùng đường RPC có sponsor=false rõ ràng, tránh Wallet Actions tự sponsor và nâng code Root.

## 3B. USD trên UI và cách chọn tiền thanh toán

UI chính hiển thị tổng USDT/USDC của chain đang chọn, với nhãn USD và ghi chú “giá trị stablecoin
quy ước”; mở chi tiết thấy số token. Chọn basis STABLECOIN_PAR_V1: 1 USDT/USDC = 1 USD quy ước,
không là giá thị trường, quote đổi tiền hoặc số dư fiat tại Privy. Nếu hiển thị market USD của provider,
đặt nhãn riêng, không trộn với số dư/quota quy ước. Testnet ghi rõ tài sản thử nghiệm.

Sổ cái giữ exact (chainId,walletAddress,tokenAddress,rawAmount,decimals). Root khả dụng, vốn đã phân
bổ tại E, và tiền escrow là trạng thái riêng; không đếm một khoản hai lần hoặc cho Agent dùng số dư Root.
Refund ATP về R: sau refund, Agent chỉ chi lại khi Root cấp vốn cho E qua hành động được chấp thuận.

Một Atom dùng **một token** trong các phương án Seller đã chấp thuận. Trước khi tạo intent/hash,
App chọn token đủ vốn ở đúng payer và matching session; ưu tiên token đã có để tránh chuyển đổi.
Ví có 40 USDT+60 USDC hiển thị 100 USD quy ước nhưng chưa trả ngay được đơn 100 USDC.
Khi thiếu token phù hợp, UI dẫn tới nạp/cấp vốn đúng token. MVP không tự swap/bridge hoặc chia một
đơn thành nhiều Atom. Tự động đổi/bridge là capability bổ sung, cần quyền riêng, quote/phí/slippage,
destination/finality và cách hồi phục; không suy quyền đó từ BUY_CREATE_AND_ESCROW hiện tại.
Không đổi token của intent đã ký hoặc Atom đã tạo; revision của ATP không cho đổi settlementToken.

## 4. Quyền Seller hiện có

| Quyền | Bit ATP | Phạm vi |
|---|---|---|
| BUY_CREATE_AND_ESCROW | 1 << 0 | Session mua trỏ E |
| SELL_ACCEPT_ORIGINAL | 1 << 1 | Mặc định duy nhất của Seller automation |
| SELL_PROPOSE_REVISION | 1 << 2 | Bật riêng khi Root cấp quyền |
| BUY_REACCEPT_TERMS | 1 << 3 | Không phải Seller; ngoài MVP này |
| BUY_CONFIRM_COMPLETION | 1 << 4 | Không tự cấp cùng quyền mua/bán |

Seller automation dùng `AcceptanceMode.SELLER`: Buyer tạo Atom rồi A gọi
`acceptOriginalWithSession`. `NONE` vẫn cần chữ ký Seller Root tại creation.
Revision chỉ đổi completion mode và thời gian trong RevisionTerms; không đổi giá,
quantity, token, người nhận tiền hoặc nội dung thương mại. Buyer vẫn phải reaccept.
Cancel pending, mở dispute và quyền Root khác không chuyển cho Agent. Inventory
issuance/increase không thuộc Seller session; không cấp ISSUER_ROLE làm đường tắt.
Settlement trả tiền bán về Root Seller, không trả A.

Seller onboarding mặc định dùng UNTIL_TIMESTAMP với expiry do Root chấp thuận và các bounds
ATP hợp lệ (minGrossValue, maxPerAtom, unit price khi có quantity, scope và time policy).
Cap bán tắt không có nghĩa đặt mọi DelegationTerms bằng 0 hoặc chọn NO_EXPIRY.
NO_EXPIRY là lựa chọn quyền riêng, phải thỏa cả các ràng buộc _validateTerms hiện hữu;
không tự suy ra từ “không giới hạn bán”. Sửa cap App không sửa session on-chain.

Nguồn: [AtomCore](../src/core/AtomCore.sol), [SessionExecutor](../src/delegation/SessionExecutor.sol),
[DelegationManager](../src/delegation/DelegationManager.sol), [ATPConstants](../src/libraries/ATPConstants.sol),
[SettlementEngine](../src/settlement/SettlementEngine.sol).

## 5. Đồng bộ thời gian CAEM, ATP và hạn mức bán

### 5.1 Kết quả đối chiếu nguồn

CAEM mô tả ý nghĩa thương mại; ATP thực thi các duration/timestamp chính xác. Đồng bộ nghĩa là
chuẩn hóa đơn vị, nguồn và mốc bắt đầu, **không gộp mọi thời hạn thành một timer**.

| Lớp thời gian | Ngữ nghĩa đã kiểm tra | Quyết định |
|---|---|---|
| CAEM commercial time | `notBefore/target/deadline/period/challengeUntil/expiry` là dữ liệu ngữ nghĩa, thường dạng string | Giữ sourceRefs và nghĩa gốc; không map theo tên trường đơn thuần |
| ATP TimePolicy | Bốn duration uint64 theo giây | Giữ ABI v2.4; adapter CAEM chuẩn hóa chính xác từng trường |
| ResolutionPolicy | negotiationWindow từ lúc mở dispute; EITHER_ROOT có thêm 14 ngày chuẩn bị trước award eligibility | Kiểm riêng, không nhét vào challengeWindow |
| Quyền và độ mới yêu cầu | intentDeadline, proposalDeadline, proof deadline/context nếu áp dụng, session.validUntil | Timestamp tuyệt đối riêng; không suy ra từ cửa sổ bán |
| Delegation periodSeconds | Chu kỳ cố định: floor((block.timestamp − session.createdAt) / periodSeconds) | Giữ nguyên; không gọi là rolling 24 giờ |
| Hạn mức bán automation | Cửa sổ trượt W, kết hợp các đơn còn giữ chỗ | Policy App riêng, không thay ATP TimePolicy hay ngân sách session |

Bốn trường có mốc khác nhau:

| CAEM safety input → ATP | Mốc tính deadline | Điều kiện |
|---|---|---|
| acceptanceWindowSeconds → acceptanceWindow | createdAt + acceptanceWindow | SELLER yêu cầu >0 |
| reacceptanceWindowSeconds → reacceptanceWindow | proposedAt + reacceptanceWindow, giới hạn bởi proposalDeadline | SELLER yêu cầu >0; Agent đề xuất không được rút ngắn full window |
| executionDurationSeconds → executionDuration | **activeAt** + executionDuration | 0 hợp lệ nếu session cho phép |
| challengeWindowSeconds → challengeWindow | executionDeadline + challengeWindow | Luôn >0 |

ACTIVE là lúc acceptOriginal, Buyer accept revision hoặc creation với acceptance NONE.
Proposal chưa phải ACTIVE. Session hết hạn không xóa nghĩa vụ của Atom đã ACTIVE.
Dispute mở trong [executionDeadline, challengeDeadline); Buyer có thể confirm sớm hơn executionDeadline.
Đúng deadline thì thao tác yêu cầu “before” đã đóng; timeout bắt đầu đủ điều kiện, nhưng vẫn cần giao dịch.
Dispute timeout chỉ chuyển sang arbitration; không tự giải ngân/hoàn tiền.

Ví dụ “giao trong 3 ngày từ lúc nhận đơn” chỉ map thành executionDuration=259200 khi “nhận đơn”
được thống nhất là on-chain ACTIVE. “Giao trước 30/09”, “3 ngày làm việc”, “bảo hành từ lúc giao”
không tự đổi thành dueDate−now hoặc challengeWindow. Cần quy tắc thương mại đã được cấp quyền,
giữ nghĩa tuyệt đối riêng; điều khoản chưa giải quyết không đủ điều kiện tự động.

**Khoảng trống CAEM hiện tại:** bản supplied atomizer 0.2.0 chưa pin ATP; registry cũ pin1.0.0.
Atomizer trong App 0.4.0 pin ATP2.1.0, runtimeVerified=false. Safety evaluator dùng đúng bốn
duration nhưng thiếu uint64 maximum, tổng horizon v2.4, resolution và session bounds.
`protocolValidity:PASS` của evaluator này không phải chứng nhận hợp lệ ATP2.4.
Profile ngành 1.1.0 là gợi ý; ví dụ challenge 3/7 ngày cho hàng hóa tiêu chuẩn không phải minimum của ATP.

Sau duyệt, bổ sung adapter v2.4: parse số nguyên chính xác; map nguồn/đơn vị/mốc; validate bốn
duration và bounds session áp dụng; kiểm intent/proposal expiry, config và tổng lifecycle horizon
cộng negotiationWindow (+14 ngày khi EITHER_ROOT) không overflow uint64. Preflight gần lúc ký;
contract kiểm lại theo block thực thi. Không tự sửa payload/hash đã ký theo gợi ý CAEM.
CAEM assessment giữ authorityEffect=NONE; sourceBindings=true do model cung cấp không thay chứng cứ.
Đơn đã nằm trong commercial policy và session được cấp vẫn tự động; nhãn CAUTION/REVIEW_REQUIRED
không tự tạo popup từng đơn. Điều khoản thiếu nguồn, ngoài bounds hoặc chưa được cấp quyền mới cần xử lý.

Nguồn: [ATPTypes](../src/types/ATPTypes.sol), [IntentValidator](../src/core/IntentValidator.sol),
[AtomCore](../src/core/AtomCore.sol), [DelegationManager](../src/delegation/DelegationManager.sol);
[schema CAEM cũ](<C:/Sinera/SINERA-DOC/Skill/caem-atomizer/assets/schemas/candidate-atom.schema.json>),
[manifest CAEM App](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/manifest.json>),
[safety evaluator](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/scripts/evaluate_time_policy_safety.py>),
[UI timing spec](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/UI_TIME_POLICY_SAFETY_SPEC.md>).

### 5.2 Hạn mức bán: cửa sổ trượt tùy chọn

Thay thiết kế reset ngày UTC/first-admission trước đây bằng **ROLLING_ACTIVE**.
Khi bật cap, chọn W=24 giờ (86400 giây), 72 giờ (259200 giây) hoặc 7 ngày (604800 giây).
Một policy Root-chain dùng chung W cho gross và quantity. Không có cap mặc định; W không tự bật cap.
UTC/Unix timestamp vẫn dùng lưu trữ và đối soát; múi giờ chỉ để hiển thị. Không reset lúc nửa đêm
hoặc sau mỗi chu kỳ kể từ admission. Không ghi W vào bốn trường TimePolicy.

- Bật độc lập từng cap; null/không có rule = không giới hạn. Từ chối 0/âm; pause là setting riêng.
- Giá trị là chuỗi số nguyên dương theo base units; UI chuyển đổi chính xác bằng decimals/unit đã pin.
- Gross trước phí: **một scope (Root,chainId,USD_PAR)** cộng USDT và USDC đã allowlist,
  chung qua token/Agent/session/sản phẩm; thay gross cap riêng từng token của bản trước.
- Chuẩn hóa bằng integer scale18: usdParRaw = tokenRaw × 10^(18−decimals), chỉ token decimals 0..18.
  Lưu tokenRaw/decimals/basisVersion gốc; không làm tròn giảm từng đơn hoặc dùng số USD làm calldata.
- Quantity: scope (Root,chainId,objectRef,quantityUnitId), chung khi cùng sản phẩm bán bằng nhiều token.
- Gộp USDT/USDC **trong cùng chain**; không cộng nhiều chain hoặc kg+giờ. Token address phải nằm
  trong allowlist đã đối chiếu ATP, không nhận theo ticker. Không cho token chưa hỗ trợ tạo đường né cap.
- Đổi token/Agent/session/unit identity không reset lịch sử. Hạn mức này dùng USD quy ước cố định,
  không tự đánh giá lại các đơn cũ theo giá thị trường.
- Phạm vi kế toán là Atom đã được worker nhận quản lý từ lần admission đầu, xuyên mọi attempt.
  Atom đó đạt ACTIVE vẫn tính một lần dù Root accept hoặc Buyer reaccept bên ngoài worker.
  Đơn manual/external chưa từng admission được báo cáo riêng, không cộng C/H. Worker không cưỡng chế
  hành động gửi ngoài; UI không gọi đây là trần mọi doanh số của Root.
- Seller action có spendValue=0; maxPerPeriod/lifetimeCap hiện có không đếm doanh số bán.

### 5.3 Công thức, mốc thời gian và giữ chỗ

Tại mỗi lần admission, t là timestamp của block canonical đã đạt finality theo cấu hình chain
và đã index đầy đủ (watermark). Watermark phải đủ mới theo ngưỡng đã pin; chưa đủ dữ liệu thì
không công bố còn quota hoặc ký mới. Không dùng giờ máy khách, thời điểm webhook tới hay DB-now
để làm tuổi của đơn. Thời gian thực thi deadline ATP vẫn do block thực thi quyết định.

Cho mỗi dimension có cap L:

```text
C(t,W) = tổng giá trị các đơn đã COMMITTED có firstActiveAt trong (t−W, t]
H      = tổng giá trị TẤT CẢ reservation còn hiệu lực, mọi tuổi/policy version
Chấp nhận đơn mới khi C(t,W) + H + giá trị mới <= L
```

Khi t=firstActiveAt+W, đơn đó ra khỏi C; không xóa record. Ví dụ một đơn ACTIVE lúc 14:30
ngày 28/09 sẽ hết đóng góp cho W=24h khi watermark tới 14:30 ngày 29/09, không phải 00:00.
ACTIVE chưa final vẫn tính H. Chuyển H→COMMITTED phải atomic, không đếm hai lần hoặc tạo khoảng trống.

firstActiveAt lấy từ event canonical + block timestamp: AtomCreated(state=ACTIVE),
OriginalTermsAccepted hoặc RevisionAccepted. Không lấy từ RevisionProposed, admission, settlement
hoặc suy ngược từ duration gốc sau revision. Lưu blockHash/logIndex để đối soát reorg.

Reserve gross+quantity và outbox trong cùng transaction trước ký; unique (chainId,Core,atomId)
qua mọi worker/session/Agent. Proposal giữ H tới Buyer reaccept hoặc kết cục pre-ACTIVE đã xác minh.
HELD/UNKNOWN dù quá 24h/72h vẫn tính đầy đủ; không TTL-release. Chỉ release khi chứng minh chưa ACTIVE
và mọi attempt đã ký/gửi không còn tạo được hiệu ứng. Một transaction revert riêng lẻ chưa đủ.
Refund/settlement sau ACTIVE không trả quota sớm; giá trị chỉ tự hết tuổi theo W.

Sửa cap/W dùng version/CAS, không đổi identity ledger. Việc đã admission giữ quota snapshot,
kể cả chưa ký; đó là reservation được giữ quyền sử dụng quota cũ. Nhưng trước ký luôn kiểm quyền
đang còn hiệu lực: enabled, revision, session/signer, expiry và trạng thái Atom. Siết cap hoặc tăng W
có thể khiến tổng hiện tại vượt cap mới; chặn admission mới, không hứa tổng luôn thấp hơn cap vừa sửa.
Tắt cap không xóa usage; bật lại tính lịch sử trước đó trong W và mọi H.

Re-admit sau release an toàn dùng cùng record, attempt mới, policy và watermark hiện tại;
không còn dayKey, không tạo Atom mới. Không tự gửi lại chỉ vì quota vừa trống.
Đổi W/bật cap cần lịch sử hoàn chỉnh; lưu ít nhất 7 ngày + margin finality/reorg/backfill đã pin,
giữ mọi live hold bất kể tuổi và lưu evidence lâu hơn nếu vận hành cần. Thiếu lịch sử thì khóa
readiness quota tới khi backfill xong. Nếu có dữ liệu thử nghiệm kiểu UTC_ADMISSION cũ,
dựng lại canonical ACTIVE history rồi mới chuyển version, không đổi tên bucket thành rolling.
Reorg sâu đóng admission/signing bị ảnh hưởng, khôi phục H nếu hiệu ứng còn chưa rõ rồi rebuild;
không đơn thuần xóa usage và retry.
Nếu có cấu hình cap token cũ, không tự cộng/max/min để tạo cap USD mới. Người dùng phải chọn
policy USD mới; rebuild raw usage/ALL holds sang scale18, giữ evidence/managed identity và pending
exposure. Chưa chuyển cấu hình xong thì giữ semantics cũ có version rõ hoặc khóa capability bị ảnh hưởng.

Đây là thiết kế App để review; chưa triển khai hoặc bảo đảm hạn mức on-chain.

## 6. Gas, ví và tiền

### Root

G là ví treasury riêng của ứng dụng, có thể quản lý như Privy wallet với signer/quyền riêng;
đường được chọn dùng Privy RPC gửi native, G có native để trả phí chính giao dịch grant.
G không phải R/A và không dùng signer của Root. Gas Station chuyển native từ G tới R đã xác minh sau
preflight thao tác, kiểm tra balance và ngân sách; chỉ cấp phần thiếu có trần.
Không auto-refill chỉ vì balance thấp. Phạm vi gồm setup, funding, revoke, reclaim,
direct checkout, Seller Root và dispute. Không yêu cầu stablecoin balance dương cho
hành động không chi token, đặc biệt revoke và Seller acceptance.

Chủ R có thể chuyển native được cấp ra ngoài; giảm lạm dụng bằng budget/rate/anti-abuse,
không hứa khóa được native. Khi quỹ thiếu, hiển thị lỗi/chờ của dịch vụ, không yêu cầu
người dùng mua BNB. Bảo tồn khả năng Root tự ký ngoài dịch vụ và ưu tiên vận hành revoke;
không hứa thoát khẩn cấp nếu toàn bộ hạ tầng trả gas đều lỗi.

### Agent

Dùng Privy App pays + TEE + chain được bật, không dùng token-gas người dùng làm fallback ngầm.
Phải kiểm chứng lần 7702 đầu với A=0 native, signer policy, delegate/implementation, caller
vào E/Core, nonce, credits và inner execution. Chưa pin SDK/address/policy ID thì chưa bật.

Cập nhật 2026-10-10: Privy tự nâng A ở lần gửi `sponsor: true` đầu tiên trên mỗi chain.
Sinera không tự ký authorization cho A. Implementation do Privy chọn và chưa được công bố;
phải ghim nó sau một lần quan sát live (V-12). Privy không có allowlist tài trợ theo ví,
nên Root chỉ được bảo vệ bằng kỷ luật request và bằng kiểm tra code của Root. ATP không
cần sửa. Xem [khảo sát](<C:/Sinera/Sinera App/docs/backend/evidence/AGENT7702-20261010/REPORT_VI.md>).

Authorization 7702 không phải quyền mua/bán. Đổi/revoke 7702 không tự revoke ATP session
hoặc xóa allowance; delegation có thể tồn tại sau giao dịch revert. Sponsor từ chối không
tự gửi unsponsored. Mất kết quả phải đối soát cả UserOperation và Atom.

### Root có code và nhiều chain

Chỉ A được nâng trong onboarding được duyệt. Kiểm tra code cả Root Buyer/Seller trên chain đích.
Root có code cần proof riêng đúng ATP/ACM trước creation. MVP không tạo proof thay Root:
dừng đường Agent với lý do tương thích; không tự downgrade/redelegate, đổi Root hoặc bỏ EITHER_ROOT.
Mỗi chain pin Core/config/Vault/DelegationManager/ACM/token/decimals/SDK/provider/finality/gas policy.
MoonPay webhook không cấp quyền hoặc xác nhận escrow; đọc balance/receipt đúng chain sau finality.
Funding SDK/route pin explicit stablecoin, không để default native. Privy useFundWallet hiện là
legacy và không hỗ trợ testnet: tách MoonPay sandbox verification khỏi ATP testnet token funding,
không coi fixture/testnet receipt là bằng chứng fiat on-ramp production.

## 7. Trạng thái hiện tại và phân tách triển khai

App có binding ATP 2.4 BSC testnet 97 nhưng /me/ai-wallet trả canActivate:false; worker và
activation chưa tích hợp. Seller signer còn TBD/BLOCKED.
Frontend automatic wallet creation đang off; balance/money movements còn preview/in-memory.
Backend có funding contract/policy nhưng funding repository/launch provider chưa được nối runtime;
không coi tạo ví, nạp MoonPay hoặc thanh toán live đã hoàn thành. Không tái dùng legacy sellerConfirmFor
hoặc bit ORINA. CAEM atomizer App còn pin2.1.0/runtimeVerified=false: phải cập nhật adapter,
schema/vector và bằng chứng; không chỉ đổi nhãn version.

Cần cập nhật QD-26/IF-070 cho Seller binding; IF-071/QD-27 tách Agent paymaster/Root Gas Station;
D-10 giữ Root EOA; cập nhật runbook/readiness/UI khi triển khai App được duyệt. Không sửa các file App
trong phạm vi hiện tại. P2 tách regression ATP được triển khai ngay và PoC provider/7702 vẫn chưa nghiệm thu.

| Bước | Đầu ra | Cổng nghiệm thu |
|---|---|---|
| P0 — Review tài liệu | Plan + tests + integration + review | Đã cho bắt đầu nhánh ATP; App chỉ kế hoạch riêng |
| P1 — Pin môi trường/thời gian | Manifest ATP/SDK/chain/token, finality/watermark/history margin; CAEM source/profile pins | Cấu hình chạy không còn placeholder; adapter TimePolicy v2.4 có vectors, không ghi secret |
| P2 — Regression/PoC | Full local regression đạt 367/367, gồm 27 Seller tests; PoC A mới=0 native sponsored buy/sell còn cần evidence | Đúng caller/quyền; inner failure được nhận diện; R không đổi code |
| P3 — App execution | Privy onboarding/RPC, MoonPay runtime, balances chain/address, binding mỗi token, CAEM adapter/worker | AUTH/TIME/PAY đạt, escrow qua Core và nguồn tiền đúng; không lộ quyền Root |
| P4 — Gas/quota | Root fee lifecycle; gross USD_PAR chung USDT/USDC, rolling ledger/index | Unlimited mặc định; race giữa tokens, scale18, W/history/reorg/held/edits qua test |
| P5 — Canary testnet | Flags, fault injection, đối soát | Test gate bắt buộc đạt; review implementation riêng |
| P6 — Rollout từng chain | Deployment pin, budget/cảnh báo/runbook | Duyệt release riêng; testnet pass không là mainnet approval |

Giữ Solidity 0.8.24/Cancun. Kiểm thử 7702 dùng runtime/profile riêng; mock/etch không thay
transaction 7702 thật. Không nâng OZ/domain trong scope. Không PoC trên ví có tiền người dùng
hoặc tự unpause stack đang lưu bằng chứng.

## 8. Nguồn và giới hạn review

- [Privy EVM networks](https://docs.privy.io/basics/react/advanced/configuring-evm-networks): EVM RPC khác phạm vi Wallet Actions.
- [Privy send transaction](https://docs.privy.io/wallets/using-wallets/ethereum/send-a-transaction): ký/gửi giao dịch từ ví.
- [Privy wallet balance](https://docs.privy.io/wallets/gas-and-asset-management/assets/fetch-balance): raw balances, bsc/testnet, custom token; USD conversion không dùng được với custom-token query.
- [Privy Wallet Actions](https://docs.privy.io/wallets/actions/overview): policy method riêng và gas behavior cần kiểm theo endpoint.
- [Privy Transfer](https://docs.privy.io/wallets/actions/transfer/overview): danh sách chain/route của tiện ích này, không là toàn bộ EVM support.
- [MoonPay on-ramp](https://dev.moonpay.com/widget/on-ramp/overview): mua crypto rồi chuyển tới ví; không thực hiện ATP escrow.


- [Privy gas overview](https://docs.privy.io/wallets/gas-and-asset-management/gas/overview): App pays có BSC/testnet; không suy ra mọi chain hỗ trợ.
- [Privy setup](https://docs.privy.io/wallets/gas-and-asset-management/gas/setup): TEE, billing, chain configuration.
- [Privy signers](https://docs.privy.io/wallets/using-wallets/signers/overview): quyền server trong phạm vi signer.
- [EIP-7702](https://eips.ethereum.org/EIPS/eip-7702): code delegation khác execution authorization và có thể tồn tại sau revert.
- [App binding](<C:/Sinera/Sinera App/supabase/functions/server/sinera-atp-deployment.ts>), [activation](<C:/Sinera/Sinera App/supabase/functions/server/sinera-account-settings-routes.ts>).
- [SNR-14.9](<C:/Sinera/Sinera App/docs/specs/SNR-14.9-i8-delegation-sessionexecutor-atp-deployed-interface-freeze-contract.md>), [vendor runbook](<C:/Sinera/Sinera App/docs/backend/runbooks/PRIVY_VENDOR_RUNBOOK_2026-09-27.md>).

Nguồn provider đối chiếu ngày 28/09/2026, chưa thử dashboard/SDK. Review tài liệu không thay
security review implementation, test results hoặc release gates ATP hiện hữu.
