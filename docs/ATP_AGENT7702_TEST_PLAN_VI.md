# Kế hoạch kiểm thử Agent 7702, Root EOA và quyền mua/bán

Ngày: 2026-09-28. Trạng thái: **full local regression ATP đạt 367/367 (gồm 27 Seller tests); App đang triển khai đợt nền tảng**.
Kết quả phải ghi riêng theo test thực tế; không suy toàn bộ ma trận đã pass từ regression ATP.
Phạm vi App tuân theo [kế hoạch riêng](SINERA_APP_AGENT7702_IMPLEMENTATION_PLAN_VI.md).
Theo dõi bằng chứng tại [tiến độ và kết quả triển khai](ATP_AGENT7702_IMPLEMENTATION_STATUS_VI.md).

Tài liệu đi cùng [kế hoạch nâng cấp](ATP_EIP7702_UPGRADE_PLAN_VI.md). ATP giữ baseline v2.4; thay đổi dự kiến ở Sinera App, cấu hình Privy, worker, ledger hạn mức và dịch vụ cấp phí. Không coi mô tả một test dưới đây là bằng chứng test đã pass.

## 1. Phạm vi và tiêu chí nghiệm thu

Người dùng chỉ nạp stablecoin đúng chain. Root là ví Privy embedded EOA do người dùng kiểm soát. Agent là ví embedded riêng được nâng EIP-7702 và được tài trợ phí qua Privy; cùng địa chỉ Agent có thể là Buyer operator và Seller delegate nhưng quyền nằm trong các session khác nhau. Gas Station cấp phí cho các hành động cần Root. Agent không được giữ quyền ký thay Root.

Luồng mua: `Agent → SessionExecutor.executeCreate → AtomCore.createAndEscrowWithSession`; `session.delegate == intent.payer == SessionExecutor`, `operator == Agent`, `refundBeneficiary == Root`.

Privy là provider ký/thực thi cho Root (`R`, người dùng ký) và Agent (`A`, signer theo quyền đã cấp); **Privy/MoonPay/paymaster không phải economic payer của ATP**. MoonPay on-ramp vào R theo đúng chain/token → xác nhận funding canonical → R ký `approve(EscrowVault)` và `createAndEscrow` qua EVM RPC `sponsor=false` khi mua thường. Với Agent: R đã ký phân bổ đúng token vào executor `E` → A gửi sponsored EVM RPC qua Privy → `E.executeCreate` → Core tạo Atom và Vault kéo token từ E. Transfer API hoặc ERC20 transfer thẳng vào Vault không thay được luồng ATP này.

Quỹ Gas Station `G` là Privy treasury EOA có app signer riêng chỉ điều khiển G. G có native coin để trả cả khoản cấp cho R lẫn phí giao dịch cấp; Root giữ user-only signer. Không dùng Wallet Actions tự nâng Root làm shortcut và không coi khoản gas grant là stablecoin payment.

Mỗi chain có thể có nhiều cặp Buyer `E + session`, mỗi cặp bind đúng một token, và nhiều Seller session bind từng token; cùng A dùng nonce coordinator chung. Chọn một token Seller đã cho phép và payer đủ vốn cho toàn bộ Atom **trước khi tạo intent/hash**. Không đổi settlementToken sau create; token switch không đổi atomId để né retry/quota. MVP không tự swap/bridge hoặc kết hợp hai token trong một Atom.

Balance chính hiển thị USD danh nghĩa theo chain, mở rộng được USDT/USDC và nơi giữ vốn. Cơ sở `STABLECOIN_PAR_V1` quy ước 1 token được allowlist = 1 USD danh nghĩa, không phải giá thị trường, số dư fiat hoặc cam kết khả năng thanh toán. R có 40 USDT + 60 USDC hiển thị 100 USD danh nghĩa nhưng không đủ trả đơn 100 USDC. Token trong R chưa phải vốn A được chi; refund về R phải được R phân bổ lại vào E trước khi Agent dùng. Tách Root khả dụng, vốn đã phân bổ, escrow và funding pending; không cộng trùng tiền đang chuyển.

Reservation thanh khoản thanh toán theo `(chainId,payerAddress,tokenAddress)` độc lập Seller quota H: `available = confirmedBalance - ALL live pending-outflow holds`. Kiểm/reserve atomic giữa các luồng chi cùng payer/token; hold broadcast/unknown không TTL-release. R→E pending không được xem là tiền khả dụng đồng thời ở cả hai ví. Mỗi bước funding/approve/create có reconciliation/idempotency riêng; thành công bước trước chưa chứng minh order đã thanh toán.

Luồng bán: `Agent → AtomCore.acceptOriginalWithSession`; Seller session có `delegate == Agent`. Mặc định chỉ có `SELL_ACCEPT_ORIGINAL`; `SELL_PROPOSE_REVISION` là quyền riêng được người dùng chọn thêm. Không mở rộng SessionExecutor thành router bán.

Nghiệm thu chính: Root và Agent bắt đầu với 0 native coin; Root có stablecoin; người dùng cấp quyền và phân bổ vốn; Agent mua và chấp nhận đơn bán trong phạm vi quyền mà không yêu cầu người dùng mua BNB/ETH hoặc ký lại từng lần. Những bước Root vẫn cần chữ ký của người dùng phải được thể hiện đúng; cấp gas không bỏ qua chữ ký đó.

Không tuyên bố mọi Root đều chạy tự động: với đường `EITHER_ROOT` đã chọn, Root có code cần proof đúng từng intent. Nhánh tự động không có proof phải dừng khi Buyer hoặc Seller Root có code; Agent có code riêng không tự tạo ra yêu cầu Root proof.

## 2. Cơ sở code và khoảng trống hiện tại

Các điểm dùng để xây oracle:

- [SessionExecutor](../src/delegation/SessionExecutor.sol): chỉ nhận operator đã bind; chỉ gọi create có session; kiểm tra payer, Root, token, refund và approval; allowance tới EscrowVault là tạm thời.
- [AtomCore](../src/core/AtomCore.sol): entrypoint Seller có session, revision, Root-only actions và state machine.
- [DelegationManager](../src/delegation/DelegationManager.sol): action bits, scope, expiry/revoke, giá sàn, quantity và spend budget.
- [ATPConstants](../src/libraries/ATPConstants.sol): `SELL_ACCEPT_ORIGINAL = 1 << 1`, `SELL_PROPOSE_REVISION = 1 << 2`; không dùng bảng bit của Marketplace cũ.
- [IntentValidator](../src/core/IntentValidator.sol) và [ArbitrationCaseManager](../src/resolution/ArbitrationCaseManager.sol): payer/caller và Root eligibility.
- [DelegationManager tests](../test/delegation/DelegationManager.t.sol) có các test giá sàn Seller; [SessionExecutor tests](../test/delegation/SessionExecutor.t.sol) kiểm tra executor. Sau khi được duyệt nhánh ATP, đã bổ sung [AtomCoreSellerDelegation](../test/core/AtomCoreSellerDelegation.t.sol) gọi trực tiếp cả hai Seller session entrypoint;27 tests mới đạt. Phạm vi và giới hạn bằng chứng ở báo cáo triển khai; App/provider chưa được chứng minh.

App hiện vẫn có balance/history/movement preview và runtime funding chưa nối hoàn chỉnh; [balance adapter](<C:/Sinera/Sinera App/Frontend/sinera-app/src/services/balance.ts>) trả preview fixtures, [funding route](<C:/Sinera/Sinera App/supabase/functions/server/sinera-v1.ts>) phụ thuộc funding provider/repository được inject. Test plan mô tả đích triển khai, không chứng nhận thanh toán live. Chain manifest phải pin SDK, generic EVM RPC capability, sponsored route và MoonPay route riêng: BSC generic EVM RPC được xét độc lập với Transfer API (BSC chưa được liệt kê ở route Transfer đã rà soát), không suy ra hỗ trợ API này từ API kia.

Privy Wallet Actions có method policy riêng, không mặc định kế thừa allowlist RPC. Đóng mọi action/API không cần cho luồng đã chọn và kiểm denial bằng capability thật; không tự gọi Wallet Actions để nâng code Root, không fallback người dùng trả gas bằng stablecoin. Root giữ EOA/no additional signer và nhận native qua Gas Station; A mới dùng 7702 sponsorship.

[Privy Wallet Balance API](https://docs.privy.io/wallets/gas-and-asset-management/assets/fetch-balance) có BSC/BSC testnet và named USDT/USDC theo chain; không cần chuyển embedded wallet sang Accounts API. Named asset mapping phải đối chiếu allowlist ATP. Custom `chain:tokenAddress` trả raw_value/decimals nhưng không kèm include_currency; fallback đọc/reconcile là RPC với địa chỉ token đã pin. Provider USD tùy chọn chỉ là market-value view có nhãn riêng, không trộn vào USD_PAR, raw spend hay quota.

`spendValue = 0` cho Seller acceptance/revision. Vì vậy `maxPerPeriod` và `lifetimeCap` của ATP v2.4 không phải hạn mức tổng doanh số bán. `periodSeconds` chia bucket cố định từ lúc tạo session, không phải cửa sổ trượt. Test phải chứng minh các ranh giới này thay vì giả định contract đã cưỡng chế quota bán của App.

## 3. Quy ước hạn mức bán để kiểm thử

Đây là **quota cửa sổ trượt của worker App**, không phải bảo đảm cưỡng chế on-chain hay cap cho toàn bộ doanh số của Root. Atom thuộc phạm vi quản lý từ admission đầu, xuyên attempts và safe release; canonical firstACTIVE vẫn commit một lần dù Root accept hoặc Buyer reaccept ngoài worker. Nguồn kế toán theo execution identity, không theo actor cuối. Đơn manual/external chưa từng admission được báo cáo riêng, không cộng `C/H`; ledger không chặn hành động đó nếu ATP cho phép. Muốn giới hạn bao phủ mọi đường thực thi cần thay đổi protocol/executor riêng, ngoài phạm vi này.

Các quy ước sau là quyết định thiết kế đề xuất trong bộ tài liệu, cần được người dùng kiểm tra trước triển khai:

| Thuộc tính | Quy ước và oracle |
|---|---|
| Bật/tắt | Quantity cap và `maxGrossUsdPerWindow` độc lập, mặc định đều `null` = không giới hạn. Gross cap là chuỗi số nguyên dương theo USD danh nghĩa raw18; quantity theo đơn vị đã định. `0`, số âm, số thực, scientific notation và overflow bị từ chối. |
| Cửa sổ | Một `W` chung cho policy `sellerRoot + chainId`, chỉ nhận `86400`, `259200`, `604800` giây tương ứng 24h, 72h, 7d. Chọn W không tự bật cap; không có reset nửa đêm hay dayKey. |
| Số lượng | Key theo `sellerRoot + chainId + objectRef + unit`. Không cộng sản phẩm hoặc đơn vị khác nhau. Đơn vị phải khớp quy ước lượng của listing/ATP; không suy diễn từ tên sản phẩm. |
| Giá trị bán | Một key chung `sellerRoot + chainId + USD_PAR`, gộp USDT/USDC allowlisted theo `STABLECOIN_PAR_V1`. `usdParRaw = tokenRaw * 10^(18-d)` với decimals d đã pin, 0<=d<=18; phép nhân nguyên chính xác, không rounding/market FX. Không gộp chain. |
| Token và bằng chứng định giá | Allowlist exact chain/address/decimals, giữ tokenRaw gốc, d, usdParRaw và valuationVersion trong mọi history/held. Cùng ticker không đủ; unsupported address/decimals/ticker fail closed, không thành token ngoài quota để lách gross cap. Decimals>18 hoặc drift phải xử lý riêng trước activation. |
| Migration gross cap | Không tự cộng/lấy max/min các cap theo token cũ để suy ra cap USD mới. Cần lựa chọn policy mới tường minh; chuyển usage từ raw token history theo metadata/version đã pin, giữ pending exposure và quota snapshot cũ. Thiếu dữ liệu thì chặn cutover/new admission liên quan, không mất H hoặc mặc định reset unlimited. |
| Đồng hồ quota | `t` là timestamp của finalized canonical watermark đã được index đầy đủ và đủ mới theo chain manifest. Lưu block number/hash/timestamp, phạm vi index đầy đủ và kiểm tra freshness; không dùng giờ client/server, latest head chưa final, thời điểm admission, settlement hay webhook làm t. Thiếu hoặc stale watermark thì fail closed ở admissions/signing liên quan. |
| Giá trị tính | Gross của intent trước phí/refund đổi chính xác sang USD_PAR raw18; quantity là lượng đơn đã kiểm tra. USD chỉ là lớp hiển thị/quota, không thay token/raw amount trong intent, escrow hoặc settlement. Báo cáo thực nhận/giá thị trường là chỉ số riêng. |
| Mức đã sử dụng | Theo từng dimension: `C = sum(committed có firstActiveAt trong (t-W, t])`; `H = sum(ALL live held)` mọi tuổi và mọi policy version cùng scope. New admission chỉ được giữ chỗ khi `new + C + H <= cap` với mọi cap bật. Commit/reconcile và reserve phải được serialize nhất quán theo watermark. |
| First ACTIVE | Lấy block timestamp từ lịch sử canonical: `AtomCreated(state=ACTIVE)` cho NONE, `OriginalTermsAccepted` cho accept gốc, `RevisionAccepted` cho reaccept. Áp dụng cho Atom đã được worker admission, kể cả Root/Buyer hoàn tất bên ngoài; chỉ Atom chưa từng được quản lý mới nằm ngoài quota. ATP không expose activatedAt trong receiptData. Lưu chain/Core/Atom, event, blockHash/logIndex và timestamp; không dùng lúc worker nhìn thấy event. |
| Finality và chuyển trạng thái | ACTIVE chưa final vẫn thuộc H. Khi lịch sử canonical đã final và nằm trong watermark đầy đủ, chuyển H sang committed đúng một lần và atomic; contribution của committed vào C do `(t-W,t]` quyết định. Event firstACTIVE đã quá W khi index lại không bị đếm sai thành doanh số mới. |
| Định danh | Unique `chainId + AtomCoreAddress + atomId` xuyên worker, ví Agent và session; không dùng sessionId làm cách tạo hạn mức mới. |
| Proposal | Giữ chỗ trước khi ký proposal. Buyer reaccept làm đơn vào `ACTIVE` thì commit một lần; proposal không được tính là doanh số đã hoàn tất. |
| Giải phóng | Chỉ release trước `ACTIVE` sau khi đối soát có kết quả cuối cùng đủ tin cậy và không còn khả năng giao dịch đang chờ tạo hiệu ứng. Rejected/expired/reverted không được suy ra chỉ từ timeout HTTP. |
| Không rõ kết quả | Giữ H dù đã lâu hơn W; không TTL-release hay tự resubmit. Retry/re-admission dùng cùng execution record; chỉ sau safe release mới tạo attempt mới theo policy và watermark hiện tại, không tạo Atom mới. Evidence attempt cũ giữ nguyên. |
| Sau `ACTIVE` | Refund/terminal sau ACTIVE không trừ raw committed hay hoàn quota; contribution chỉ tự hết khi firstActiveAt ra khỏi `(t-W,t]`. Không diễn giải cancel pending trước ACTIVE thành cancel sau ACTIVE. |
| Sửa cấu hình | Tạo version mới, không reset raw ledger. Mọi live held giữ snapshot quota đã admission, kể cả chưa ký; new admission dùng policy/W mới và tính toàn bộ H. Trước ký vẫn đọc lại enabled, allowRevision, session, signer, expiry và readiness. Siết cap có thể làm usage hiện hữu vượt cap mới: chặn new admission, không tuyên bố invariant luôn usage<=cap và không hủy âm thầm held đã nhận. |
| Đổi W/bật cap | Tính lại C từ raw history đầy đủ cho W mới, gồm giao dịch khi cap tắt; H giữ nguyên. Tăng W/bật cap khi thiếu lịch sử hoặc watermark đầy đủ thì fail closed đến khi backfill/reconcile xong. Giảm W không xóa history, không giảm H. |
| Khi tắt/lưu giữ | Không chặn vì quota số bán nhưng vẫn ghi mọi worker execution/commit để bật lại. Retention raw history ít nhất 7d cộng margin của chain manifest; giữ tất cả live held không phụ thuộc tuổi. Session, giá sàn, tài sản, finality/readiness và gas budget độc lập vẫn có hiệu lực. |
| Reorg sâu | Khi canonical history đã dùng bị thay thế, đóng băng admissions/signing bị ảnh hưởng; khôi phục H cho execution chưa rõ, rebuild history/watermark và tính lại C. Dedup một lần trong mỗi lịch sử canonical; không đếm cả event orphan lẫn replacement. Chỉ mở lại khi đối soát hoàn tất. |

Ví dụ: gross cap 100 USD danh nghĩa, C=60 từ USDT và H=30 từ USDC thì đơn 10 USD danh nghĩa được nhận, đơn 11 bị chặn trước ký. Tất cả quy về raw18; chuyển token/session không có cap thứ hai. H=30 vẫn tính cả khi đã giữ chỗ hơn 24h. FirstACTIVE đúng t-W bị loại khỏi C, đúng t được tính; qua nửa đêm không reset gì. Siết cap xuống 80 khi usage là 90 thì remaining=0 và chặn admission mới, không xóa 10 usage. Cap tắt không tạo cap ngầm.

## 4. Môi trường và bằng chứng

| Tầng | Cách kiểm thử dự kiến | Bằng chứng cần lưu |
|---|---|---|
| Unit App | Schema/policy, CAEM→ATP TimePolicy, calldata builder, integer arithmetic, reconciliation với watermark và chain clock cố định | Test ID, nguồn/provenance/default được chọn, bốn duration đã resolve, timestamps, expected/actual, revision code |
| Integration App | DB test riêng, transaction/unique constraint, nhiều worker, provider lỗi, canonical indexer/backfill/reorg và MoonPay funding callbacks | Raw token/USD_PAR ledger trước/sau, valuation/decimals/policy/W/cap snapshots, C/H, canonical watermark/freshness/completeness, funding/firstACTIVE identities, idempotency, trace thứ tự |
| Contract regression | Test ATP v2.4 và luồng Seller bổ sung; fuzz/invariant nơi có tài sản/quyền | Lệnh, compiler/profile, kết quả; assertion state/balance/allowance/events |
| Local 7702 thật | Node hỗ trợ 7702; authority authorization và execution thật | Code delegation tại địa chỉ Agent, chain, nonce, caller trace, transaction receipt |
| Privy testnet | TEE/signer/provider/account implementation được bật thực tế; sponsor thật | Provider request ID, user operation hash nếu có, receipt, trạng thái sponsor, caller/balance |
| Pilot mỗi chain | Deployment ATP/token/provider đã pin riêng; chỉ tài khoản và ngân sách thử nghiệm được duyệt | Chain matrix, kết quả tương tự testnet, mức phí và cảnh báo |

Không dùng `vm.etch` hoặc mock account thay cho nghiệm thu EIP-7702. Mock vẫn hữu ích cho unit tests nhưng không chứng minh authorization, nonce, bundler, paymaster hoặc SDK policy tương thích thực tế.

Giữ Solidity `0.8.24` và profile release `cancun` hiện tại. Nếu cần môi trường thực thi 7702 mới hơn, dùng node/profile kiểm thử tách biệt; không âm thầm đổi compiler hoặc bytecode release ATP. Không in authorization private key, Privy secret, chữ ký có thể tái sử dụng hoặc dữ liệu người dùng vào evidence.

## 5. Test quyền, onboarding và cấu hình chain

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| AUTH-01 | Onboarding Root và Agent | Hai địa chỉ khác nhau; Root code rỗng trong nhánh được chọn; Agent có đúng delegation implementation đã duyệt trên chain đó. |
| AUTH-02 | Privy login/link wallet chưa cấp session | Không được mua/bán. Login, liên kết ví và kế hoạch AI được duyệt không thay session/signing authority. |
| AUTH-03 | Session đúng đã có | Tái sử dụng khi Root/delegate/operator/token/scope/expiry khớp; không yêu cầu cấp lại mỗi đơn. |
| AUTH-04 | Session trỏ delegate khác hoặc executor sai operator | Dừng với lỗi binding; không đổi địa chỉ/cấp quyền mới ngầm. |
| AUTH-05 | Buyer/Seller và nhiều token dùng cùng Agent | Các cặp Buyer E+session và Seller session bind đúng token/vai trò; Buyer delegate là E, Seller delegate là A. Một nonce coordinator theo A-chain; không tráo session/token hoặc suy ra quyền bán từ quyền mua. |
| AUTH-06 | Bất kỳ additional/session/service signer nào gắn vào Root, kể cả của bên thứ ba | Không cho ví đó đi qua Root eligibility của thiết kế này; không chỉ kiểm signer do Sinera cấp. Root vẫn có owner ký trong phiên người dùng; backend không có quyền ký thay Root. |
| AUTH-07 | Signer bị thu hồi, session hết hạn/revoke/revokeAll | Mỗi lớp từ chối đúng; không fallback Root signer; race kiểm tra rồi revoke vẫn được contract chặn. |
| AUTH-08 | Bit quyền/ABI Marketplace cũ hoặc CAEM pin cũ | Từ chối trước ký; version phải là binding v2.4 được chấp nhận. `1 << 3` không được diễn giải là Seller accept. |
| AUTH-09 | Chain, Core, token hoặc config bị tráo | Từ chối; không ký giao dịch chain A bằng manifest chain B. Token chỉ giống ticker không được chấp nhận. |
| AUTH-10 | Root tự nâng code sau khi đã enable | Kiểm tra lại trước execution; nhánh không proof chuyển trạng thái cần xử lý, không gửi mù rồi báo gas lỗi. |
| AUTH-11 | Buyer hoặc Seller Root có code và thiếu/sai proof | Không tạo Atom; phân loại eligibility, không phân loại thiếu native coin. Có proof đúng chỉ được dùng trong nhánh hỗ trợ riêng. |
| AUTH-12 | Plan/CAEM chứa calldata hoặc địa chỉ do model sinh | Worker dựng lại từ schema, allowlist và nguồn xác minh; không dùng output model như lệnh ký tùy ý. |
| AUTH-13 | Rolling cap null và builder tạo Seller session | Không map “không giới hạn bán qua worker” thành mọi ATP bound bằng 0 hoặc NO_EXPIRY. Mặc định dùng UNTIL_TIMESTAMP với expiry do Root chấp thuận, minGrossValue>0, maxPerAtom hợp lệ, minUnitPrice theo asset/quantity và time/policy bounds đúng _validateTerms. NO_EXPIRY cần lựa chọn quyền riêng và đủ bounded scope/nonzero period bounds; sửa App quota không mutate session on-chain. |

## 6. Test gas và Agent 7702 thật

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| GAS-01 | Agent chưa upgrade, 0 native; lần mua sponsored đầu tiên | Authorization/upgrade và execution thành công qua provider thật; không cần nạp native cho Agent; caller đến executor là Agent. |
| GAS-02 | Agent đã upgrade, 0 native; mua lần tiếp | Không yêu cầu Root ký lại; sponsor trả phí; không tự động redelegate sang implementation khác. |
| GAS-03 | Agent 0 native; Seller accept và proposal được phép | Caller AtomCore là Agent; operation status và Atom state xác nhận hiệu ứng; ví relayer/paymaster không trở thành delegate. |
| GAS-04 | Provider báo thành công request nhưng chưa có receipt | Chưa báo đơn thành công; giữ pending và đối soát user operation/transaction/Atom. |
| GAS-05 | Outer transaction thành công nhưng operation/call fail | Không commit đơn hoặc giải phóng held chỉ dựa trên status outer transaction. Đọc kết quả execution và chain state. |
| GAS-06 | Sponsor hết ngân sách, rate limit, unsupported chain, TEE/config thiếu | Lỗi đúng loại; không tự gửi lại dạng người dùng trả phí; không hiện yêu cầu người dùng nạp BNB cho đường Agent. |
| GAS-07 | Upgrade thành công nhưng call mua revert | Ghi nhận delegation có thể vẫn tồn tại; đọc lại code/nonce. Không giả định revert đã hủy 7702. |
| GAS-08 | Authorization chain/nonce sai, replay, hai worker cùng nonce | Không có hiệu ứng trái phép/đơn trùng; retry tạo authorization/execution mới chỉ sau đối soát trạng thái cũ. |
| GAS-09 | Signer policy bị thử bằng target/selector/value/data trái phép | Chặn ở lớp policy thực tế; test sponsored SDK route, không chỉ signer route thông thường. Nếu vendor policy không biểu đạt đủ, activation bị chặn đến khi có control tương đương đã review. |
| GAS-10 | Code implementation Agent thay đổi, bị clear hoặc drift phiên bản | Readiness phát hiện; không ký tiếp theo giả định cũ; session không được coi là tự thu hồi vì delegation code đã clear. |
| GAS-11 | Root 0 native cần tạo session, cấp vốn, mua trực tiếp | Gas Station ước tính và cấp phần thiếu trong hạn mức; người dùng vẫn ký các giao dịch Root; balance native được xác nhận đủ trước gửi. |
| GAS-12 | Root 0 native cần revoke/sweep/thoát hoặc Seller thao tác trực tiếp | Luồng an toàn vẫn dùng được, không yêu cầu Root mua native; giao dịch chỉ Root được gọi vẫn do Root ký. |
| GAS-13 | Seller không có stablecoin nhưng cần accept | Có thể được cấp gas cho hành động không phải chuyển tiền hàng; không dùng điều kiện Buyer balance cho Seller. |
| GAS-14 | Hai request đồng thời xin cấp phí cho cùng thao tác | Không cấp lặp vượt chính sách; lấy balance/các khoản top-up pending vào tính phần thiếu. |
| GAS-15 | Người dùng chuyển native được cấp đi hoặc xin lặp | Không vượt ngân sách/rate limit của Gas Station; không tự rút stablecoin từ Root để bù. |
| GAS-16 | Giá gas thay đổi, top-up bị pending/replaced/reorg | Ước tính lại trong trần được duyệt; không vòng lặp cấp vô hạn; trạng thái nguồn tiền và bước Root rõ ràng. |
| GAS-17 | Top-up Root qua Gas Station | Native transfer từ G Privy treasury EOA tới R đã xác minh; G app signer riêng và có native trả grant+tx fee. Root chỉ user signer, sponsor=false EVM RPC, không native sponsorship/Wallet Actions upgrade; code Root vẫn rỗng. |

### 6.1. Test thanh toán Privy, MoonPay và số dư EVM

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| PAY-01 | MoonPay launch binding | Server bind user/current Root, chain/network, exact allowed token address, funding intent/provider ID và route đã pin. Không cho client đổi đích sang A/E/Vault hay chain/token khác; địa chỉ EVM giống nhau giữa chain không đủ để match. |
| PAY-02 | MoonPay hosted completion/callback hoặc provider status success | Chưa coi tiền đã đủ tiêu hoặc Atom đã trả. Xác minh provider transaction và canonical chain transfer/balance đúng Root-token-chain, lượng thực nhận và finality; phí/quote fiat không được dùng làm tokenRaw nhận. |
| PAY-03 | Webhook giả, duplicate/out-of-order hoặc replay | Xác minh nguồn theo provider contract, lookup dữ liệu authoritative; unique provider/funding/chain event identity. Không credit hai lần, không downgrade terminal đúng bằng event cũ, không đưa client callback thành funding proof. |
| PAY-04 | Funding sai token, chain, Root hoặc amount so với quote | Đối soát sự kiện raw thực tế; không gán tiền nhầm funding intent/account. Pending/mismatch giữ trạng thái cần xử lý; không gửi thanh toán dựa quote hoặc USD display dù ví khác có tiền. |
| PAY-05 | Funding provisional, reorg, RPC mâu thuẫn hoặc index gap | Chưa đánh dấu spendable canonical khi chưa đủ chain finality/completeness; reorg invalidate proof và đối soát lại. Pending deposit không được cộng thêm vào balance on-chain đã chứa cùng tiền. |
| PAY-06 | R mua thường sau MoonPay | Người dùng ký qua Privy EVM RPC sponsor=false: approve đúng Vault rồi Core.createAndEscrow; payer/caller=R, token bị Vault kéo từ R. Privy/backend/provider không trở thành payer hoặc được quyền ký Root ngoài phiên người dùng. |
| PAY-07 | Agent mua sau Root phân bổ vốn | R đã ký funding E đúng token; A qua Privy sponsored EVM RPC gọi E.executeCreate; Core caller/payer=E và Vault pull E. Allowance transient kết thúc về 0; token A/Root còn nhiều không bù thiếu token E. |
| PAY-08 | Transfer API hoặc ERC20 transfer trực tiếp vào Vault thành công | Không đánh dấu ATP paid/escrowed nếu thiếu createAndEscrow đúng Atom và canonical escrow accounting. Một native/token transfer thành công không thay intent/approval/Core call; không tự gửi thêm để thử sửa. |
| PAY-09 | Ma trận capability từng chain | Pin SDK/version và kiểm độc lập wallet EVM RPC, Wallet Balance API, sponsorship, Transfer API, swap/bridge và MoonPay routes. BSC generic EVM RPC không bị tắt vì BSC chưa được liệt kê trong Transfer API, cũng không dùng RPC support để hứa Transfer/swap/on-ramp hỗ trợ. |
| PAY-10 | Embedded wallet đọc balance BSC/BSC testnet | Dùng Wallet Balance API hiện hữu cho đúng network, không yêu cầu chuyển sang gated Accounts API. Identity nội bộ=(chainId,walletAddress,tokenAddress); không gộp bằng EVM+symbol. Named USDT/USDC mapping phải match ATP allowlist. |
| PAY-11 | Named asset thiếu trên chain hoặc custom token query | Named absence/error không biến thành 0 tiền hoặc tự chọn token khác. Custom chain:tokenAddress giữ raw_value/decimals; không gọi include_currency trên route không hỗ trợ. RPC fallback chỉ đọc/reconcile exact pinned token, không bypass write policy. |
| PAY-12 | Provider include_currency=usd và USD_PAR | Named provider marketUSD có thể hiển thị riêng với basis/time; custom query không có USD thì tự tính nominal STABLECOIN_PAR_V1 từ raw+d đã pin. Không trộn marketUSD vào nominal tổng, raw spendability hoặc rolling gross counter. |
| PAY-13 | R có 40 USDT+60 USDC, đơn yêu cầu 100 USDC | Hiển thị 100 USD danh nghĩa theo chain và breakdown đúng; payment fail insufficient exact token. Không auto swap/bridge, split Atom, đổi token sau hash hoặc giả định hai stablecoin interchangeable trong Vault. |
| PAY-14 | Chọn token cho một Atom trước intent | Chọn duy nhất token trong seller-authorized/listing allowlist, payer có đủ full amount và session tương ứng. Sau create không sửa token/raw; quyền đổi phương thức trước intent không thành quyền ký lại terms đã cam kết. |
| PAY-15 | Nhiều Buyer executor/session và Seller session theo token | Chọn E/session đúng Root-chain-token-config; Seller delegate A có bit/token đúng. Cùng A chia nonce coordinator, phối hợp user operation/authorization nonce; không collision hoặc dùng USDT session ký đơn USDC. |
| PAY-16 | Root balance, executor allocation và escrow cùng được đọc | UI phân loại vốn R chưa phân bổ, vốn E có thể dùng theo session và principal escrow. Escrow/funding hoặc bridging pending không thuộc availableUSD; tổng theo chain không double-count movement R→E hoặc E→Vault. Root token không là Agent spendable. |
| PAY-17 | Refund từ ATP về R | Canonical refund tăng đúng Root balance; không tự tăng vốn E/Agent. Agent dùng lại chỉ sau giao dịch Root funding E được người dùng ký và xác nhận; ledger bán đã firstACTIVE không hoàn quota theo refund. |
| PAY-18 | R và A cùng 0 BNB/ETH | R nhận native transfer qua Gas Station rồi người dùng ký; A dùng 7702+paymaster. Không bật sponsorship nâng Root, không gắn additional signer Root, không rút USDT/USDC trả gas ngầm. |
| PAY-19 | Wallet Actions bypass RPC method policy | Thử Transfer/swap/bridge/sign/upgrade API ngoài nhu cầu bằng các policy routes riêng. Deny được chứng minh trên từng method; RPC allowlist không được xem là đã khóa Wallet Actions. Không opportunistic upgrade/redelegate Root để tiện thanh toán. |
| PAY-20 | Provider request/outer receipt success nhưng Core inner call revert | Đối soát call/user operation và Atom/escrow; không báo paid/ACTIVE, không commit quota theo provider success. Phân biệt funding success với ATP payment success và sponsorship success. |
| PAY-21 | Timeout sau signer/submit, không có tx hash | Giữ cùng execution record/nonce/provider request identity; lookup canonical state trước retry. Không tạo Atom mới hoặc charge/fund lần nữa vì thiếu hash; giữ liquidity hold và Seller quota H nếu flow có, không đánh đồng hai ledger. |
| PAY-22 | Sponsor failure hoặc token-gas route xuất hiện | Không fallback token gas, người dùng trả native, swap hay bridge mà chưa có policy riêng. Báo đúng sponsorship/readiness lỗi; không dùng stablecoin balance làm chứng cứ có native gas. |
| PAY-23 | Stablecoin watchlist/provider đổi địa chỉ hoặc decimals | Đối chiếu chain manifest/ATP admission, decimals/contract address và valuationVersion trước balance/funding/payment. Ticker giống hoặc named route mới không tự được chấp nhận; block activation trên chain/token chưa review. |
| PAY-24 | Funding runtime chưa inject hoặc balance/movement vẫn preview | Production thể hiện not connected/not available theo adapter; không dùng fixture balance để approve/create, không báo MoonPay/Privy live-ready từ test plan hoặc mock success. |
| PAY-25 | Nhiều chain có cùng Root và stablecoin ticker | Balance USD_PAR và quota riêng theo chain; tiền chain A không làm chain B spendable. MVP không cầu nối tự động; mở đúng MoonPay route và funding exact chain trước thanh toán. |
| PAY-26 | Token amount 1 raw unit, số rất lớn hoặc display làm tròn | Raw on-chain amount, allowance, escrow và USD_PAR integer giữ chính xác xuyên SDK/schema/storage; số hiển thị làm tròn không trở lại input thanh toán. Token/service fees không bị cộng/trừ ngầm vào gross intent. |
| PAY-27 | Hai luồng cùng chi confirmed balance của R hoặc E | Liquidity hold theo chain-payer-token, tách Seller quota H; atomic admission chỉ dùng confirmed balance trừ ALL live pending outflow. Unknown/broadcast hold không TTL-release; khác token/payer không lấy tiền bù nhau. |
| PAY-28 | Funding R→E pending, hai tab human checkout xen kẽ approve, retry từng bước | Pending transfer không tăng spendable ở E hoặc cộng trùng tổng; funding/approve/create lưu stage/idempotency riêng. Root coordinator(chain,R) serialize approve0/approve/create+reconcile theo token/Vault: thử order100 và50 trên balance200 để chứng minh lệnh approve không ghi đè nhau. External nonce/allowance change phải đọc lại/đối soát. Approval success chưa paid; unknown không tạo Atom/funding mới. |
| PAY-29 | G thiếu native hoặc bị cấp quyền quá rộng | G phải đủ grant+fee; thiếu thì Root flow pending lỗi đúng loại, không chi stablecoin/upgrade Root. G app signer không được ký R/A hoặc generic treasury action ngoài budget/allowlist đã chọn. |
| PAY-30 | Funding SDK mặc định native hoặc thử nạp thẻ vào testnet | Pin explicit stablecoin/chain/Root/provider; không dùng default native-currency hoặc onUserExited làm funding proof. Privy useFundWallet legacy không hỗ trợ testnet: kiểm MoonPay sandbox riêng và ATP testnet bằng token thử nghiệm được duyệt; không giả route live BSC97. Mainnet on-ramp readiness cần evidence riêng trên route được hỗ trợ. |

## 7. Test Buyer và Seller trên ATP

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| BUY-01 | Happy path từ Agent sponsored | Đúng operator tại executor, payer/delegate là executor tại Core; token bị trừ đúng gross từ executor, escrow tăng đúng gross, refund về Root. |
| BUY-02 | Root còn tiền nhưng executor thiếu vốn | Không tạo Atom, không tự rút Root; thông báo cần phân bổ vốn với chữ ký Root. |
| BUY-03 | Approval khác gross, approve nhầm Core, sai token/config/refund | Bị từ chối; allowance thành công kết thúc bằng 0 tới đúng Vault; không có approval vô hạn phát sinh. |
| BUY-04 | Escrow/Core revert hoặc token debit không đúng | Toàn bộ state/token thay đổi trong call revert đúng; không commit app order; xử lý lỗi khác biệt với sponsor failure. |
| BUY-05 | Sai seller/object/asset/policy, vượt giá/quantity/time bounds | Bị ATP chặn dù signer và sponsor vẫn hoạt động. |
| BUY-06 | Nhiều lần mua cạnh tranh period/lifetime budget | Không vượt budget on-chain; app không đánh dấu thắng cả hai khi chỉ một call thành công. |
| SELL-01 | Chỉ bật accept, session đúng, đơn pending hợp lệ | `acceptOriginalWithSession` vào `ACTIVE`; caller Agent; asset reserve thành công; người nhận tiền bán vẫn Root. |
| SELL-02 | Chỉ bật accept nhưng thử propose | Bị chặn trước ký và bởi ATP action check; không suy ra quyền propose từ accept. |
| SELL-03 | Opt-in propose với bit riêng | Chỉ sửa các field của `RevisionTerms`; không đổi giá, lượng, token, buyer/seller hoặc người nhận tiền. Buyer phải reaccept để kích hoạt. |
| SELL-04 | Sai delegate/Root/session; gọi Seller qua Buyer executor | Revert hoặc policy reject; executor không được phép chuyển tiếp Seller selector. |
| SELL-05 | Giá dưới minGross/minUnitPrice, quantity quá lớn hoặc scope sai | Revert cả ở accept và propose theo action/config thích hợp. Có test số lớn và quy tắc nhân giá tránh overflow/truncation. |
| SELL-06 | Proposal deadline/reacceptance window/time bounds sai | Revert; không có revision hoạt động hoặc budget/asset thay đổi một phần. |
| SELL-07 | Đơn hết deadline, sai state hoặc đã accept | Không gửi lại thành công giả; dedup không tạo lần bán thứ hai. |
| SELL-08 | Inventory không đủ hoặc reserve asset revert | Atom không vào ACTIVE; các thay đổi của transaction rollback; held chỉ release sau đối soát đầy đủ. |
| SELL-09 | Agent thử cancel, dispute, tự Buyer-complete hoặc đổi recipient | Bị chặn theo quyền hiện hành; không mở rộng Seller session sang các hành động Root-only. |
| SELL-10 | `AcceptanceMode.NONE` với chữ ký delegate | Không được coi là chữ ký Seller Root; default tự động dùng SELLER acceptance. Nhánh NONE chỉ chạy nếu có đúng consent Root. |
| SELL-11 | Seller volume vượt số đã đặt ở maxPerPeriod/lifetimeCap | Chứng minh spend counters Seller không tăng vì spendValue=0; không trình bày hai field này như rolling sales cap. |
| SELL-12 | ATP cho phép Seller action nhưng App rolling cap không đủ | New admission bị chặn trước signer; test gửi ngoài worker chứng minh quota App không phải on-chain. Existing held giữ snapshot quota và vẫn chịu live-authority recheck. |

## 8. Test schema, phép tính và UX hạn mức tùy chọn

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| CAP-01 | Tài khoản mới, hai cap null | Hiển thị không giới hạn; không đặt cap ngầm; đơn lớn vẫn được xét theo session và điều kiện ATP. |
| CAP-02 | Chỉ bật quantity, chỉ bật gross, bật cả hai | Kiểm tra độc lập từng dimension; chỉ admit khi tất cả cap được bật còn đủ. |
| CAP-03 | Null/0/âm/decimal/exponent/overflow/field thiếu | Null có nghĩa tắt; mọi cap bật không hợp lệ bị từ chối, không đổi 0 thành vô hạn. Tài khoản mới dùng default được version hóa; legacy per-token policy thiếu grossUSD không tự migrate thành unlimited, phải theo CAP-23. |
| CAP-04 | USDC/USDT decimals 6/18/khác, trên JS safe integer | Tính usdParRaw=tokenRaw*10^(18-d) bằng integer chính xác với 0<=d<=18; giữ source raw/d/version, không float/rounding. Kiểm overflow và decimals>18 fail closed; display không sửa tokenRaw. |
| CAP-05 | Cùng ticker khác địa chỉ hoặc khác chain | Allowlisted addresses cùng Root-chain gộp USD_PAR, chain khác tách. Unknown address/ticker hoặc named mapping không khớp không thành bucket không cap để né giới hạn; fail closed. |
| CAP-06 | Cùng Root, object khác hoặc unit khác | Quantity ledger tách đúng; unit không biết phải xử lý trước bật cap, không cộng quả/kg/giờ. |
| CAP-07 | Đúng biên, lớn hơn một raw unit, nhỏ hơn một raw unit | `new+C+H == cap` được phép, `> cap` chặn new admission; C dùng cửa sổ tại watermark, H không lọc tuổi/version. |
| CAP-08 | Đổi Agent, token hoặc session cùng Seller Root-chain | Không reset/nhân gross USD_PAR quota; quantity scope cũng giữ nguyên. Bán bằng USDT và USDC qua các Seller session khác nhau chia sẻ gross cap; Buyer spend budget vẫn là cơ chế riêng. |
| CAP-09 | Cap đang tắt nhưng ATP floor/scope/expiry không thỏa | Vẫn từ chối đúng quyền; “không giới hạn bán qua worker” không thành “không giới hạn mọi quyền”. |
| CAP-10 | Cap tắt nhưng gas anti-abuse budget hết | Báo đúng hạn mức vận hành gas; không nói người dùng đã đặt giới hạn bán và không âm thầm bật cap. |
| CAP-11 | Hạn mức không đủ | Giữ đơn với lý do/chỉ dẫn phù hợp trong thời gian còn hợp lệ; không âm thầm xóa hoặc hứa chắc giữ được đơn qua acceptance deadline. |
| CAP-12 | Hiển thị giờ địa phương, DST và nửa đêm | UI mô tả 24h/72h/7d vừa qua theo watermark; không hứa reset nửa đêm. Đổi timezone/client clock không đổi C/H. Hiện thời điểm dữ liệu được xác nhận và trạng thái chưa đủ mới. |
| CAP-13 | Client/model sửa gross, quantity, unit, token hoặc decimals | Lấy gross/token/parties từ AtomCreated đúng Core và đối chiếu escrow; quantity từ AtomPolicySnapshot/receiptData; decimals/valuation từ manifest đã pin, không từ client. ReceiptData không có gross; nguồn/hash listing phải khớp. Tính USD_PAR chính xác, không reserve giá trị nhỏ hơn đơn ký. |
| CAP-14 | Quantity không áp dụng hoặc thiếu mapping object/unit đáng tin | Không bịa quantity để vượt cap; cấu hình cap chỉ nhận dimension có nghĩa rõ. Nếu cap đang bật mà không thể đánh giá đúng thì dừng trước signer với lỗi cấu hình. |
| CAP-15 | Client sửa ledger, policy hoặc Root scope của tài khoản khác | Không được phép; server kiểm ownership/version; không có API cho client reset H/raw committed hoặc tráo firstActiveAt/watermark. |
| CAP-16 | Cùng object/unit được bán bằng USDT và USDC | Quantity dùng chung scope; gross cộng chung USD_PAR tại cùng Root-chain/W. Ví dụ 60 USD_PAR USDT committed+30 USD_PAR USDC held chỉ còn 10 dưới cap100, không thêm 100 cho token thứ hai. |
| CAP-17 | Chọn W và gửi W không hỗ trợ | Chỉ nhận 86400/259200/604800 giây, một W cho policy Root-chain; 0, âm, fraction, 48h hoặc mỗi dimension một W bị từ chối. Chọn W khi hai cap null không tự bật giới hạn. |
| CAP-18 | Watermark thiếu, stale, chưa final hoặc index có lỗ | Fail closed admissions/signing liên quan theo chain manifest; không thay bằng Date.now/latest head hoặc lấy watermark chain khác. Thử đúng ngưỡng freshness và hai phía ngưỡng. |
| CAP-19 | FirstACTIVE ở t-W-1, t-W, t-W+1, t, t+1 | C chỉ bao gồm `(t-W,t]`; event sau watermark chưa được commit vào C. Test đủ ba W; contribution đến biên trái tự age out mà raw record còn nguyên. |
| CAP-20 | H tuổi lớn hơn 7d và qua nhiều policy version | Toàn bộ live H cùng scope vẫn được tính; tuổi/window/current version không làm mất reservation. |
| CAP-21 | USD_PAR cap null, 0 và nhập giá trị hiển thị | Null mặc định unlimited; 0 invalid. UI chuyển amount danh nghĩa được nhập sang maxGrossUsdPerWindow raw18 chính xác; không dùng Number/market price hay USD hai chữ số đã làm tròn để compare. |
| CAP-22 | USDT/USDC market price depeg hoặc providerUSD thay đổi | USD_PAR vẫn theo STABLECOIN_PAR_V1 1:1 có nhãn rõ; market-value view riêng không đổi cap/usage hoặc signed raw amount. Không nói nominalUSD là tiền mặt rút được. |
| CAP-23 | Migration cap token cũ sang cap USD chung | Không tự sum/max/min cap cũ. Có lựa chọn policy mới tường minh; backfill raw history chuyển đúng decimals/version, mang toàn bộ live H/snapshots; thiếu metadata/history thì chặn cutover và new admission liên quan, không reset unlimited. |
| CAP-24 | Thêm stablecoin/address mới hoặc decimals drift | Token watchlist/manifest pin chain/address/decimals/valuation/version trước admission; không chỉ dựa ticker hay provider named asset. Reconcile lịch sử/H khi thay metadata; unsupported không được đi ngoài gross quota. |

## 9. Test đồng thời, vòng đời và chỉnh hạn mức

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| LED-01 | Hai worker tranh phần cap cuối | Transaction atomic chỉ admit tập đơn không vượt cap; không check-then-write rời rạc. |
| LED-02 | Cùng Atom qua hai request/Agent/session | Unique `chain+Core+atomId` cho một record/reservation; trả cùng trạng thái/idempotency result, không trừ hai lần. |
| LED-03 | Cùng atomId nhưng chain/Core khác | Định danh execution khác; đúng Root-chain cộng gross USD_PAR dù token/Core khác, quantity theo object/unit. Không gộp quota giữa chain. |
| LED-04 | Proposal pending rồi Buyer reaccept | H một lần khi proposal admission; proposal không phải firstACTIVE. ACTIVE chưa final vẫn H; canonical final RevisionAccepted chuyển H→committed atomic một lần, C theo firstActiveAt và W tại watermark. |
| LED-05 | Proposal expired hoặc transaction revert chắc chắn trước ACTIVE | Release đúng một lần sau reconciliation và loại trừ mọi attempt cũ còn có thể tạo hiệu ứng; không tính committed. Nếu Atom vẫn còn khả năng accept thì new attempt dùng cùng execution record, policy/W và watermark hiện tại, không tạo Atom mới. |
| LED-06 | Worker chết sau reserve, trước signer | Reconciler xác minh chưa có signing/submission đang có thể tạo hiệu ứng trước release. Không dùng thời gian lease làm bằng chứng thất bại on-chain. |
| LED-07 | Worker chết sau signer/submission, trước ghi hash | Trạng thái unknown giữ held; tra cứu provider id/nonce/Atom để khôi phục; không gửi bản sao. |
| LED-08 | HTTP timeout rồi chain thành công | H giữ nguyên khi unknown hoặc ACTIVE chưa final; canonical final firstACTIVE trong watermark đầy đủ mới commit một lần; không dùng webhook time. |
| LED-09 | Tx bị dropped/replaced hoặc RPC mâu thuẫn | Phân loại theo transaction/nonce/Atom và finality policy; chưa có kết luận cuối thì giữ held. |
| LED-10 | Reorg trước finality | ACTIVE provisional vẫn H; reconcile lại receipt/state và không release khi execution còn có thể thành công. Không commit từ head/event chưa final. |
| LED-11 | Admission sát nửa đêm, firstACTIVE sau nửa đêm | Không reset quota hay tạo bucket ngày. Khi final, firstActiveAt là timestamp canonical event; C được tính theo watermark/W hiện tại, không theo admittedAt. |
| LED-12 | Unknown/held qua 24h, 72h, 7d | H vẫn tính toàn bộ; không tự release/resubmit dù C đã age out. Admission mới vẫn chịu H còn sống. |
| LED-13 | Refund/settlement sau firstACTIVE | Raw committed không giảm; C chỉ giảm khi firstActiveAt ra khỏi cửa sổ, không có refund churn. Pending cancel trước ACTIVE được xử lý riêng. |
| LED-14 | Siết cap thấp hơn C+H khi đang held | Giữ existing quota snapshot, kể cả held chưa ký; báo usage có thể vượt cap mới và remaining=0, chặn new admission. Không ép invariant toàn cục C+H<=newcap hoặc xóa exposure. |
| LED-15 | Bật cap sau nhiều đơn khi cap tắt | Backfill đủ W mới và watermark đầy đủ trước admission; tính worker history ghi lúc cap tắt và ALL H. Thiếu history thì fail closed, không reset usage. |
| LED-16 | Tắt cap rồi bật lại sau đổi W | Cap tắt không chặn do số bán nhưng raw ledger tiếp tục ghi; bật lại tính C theo W mới và ALL H; không xóa history/reservations. |
| LED-17 | Hai cập nhật policy đồng thời | Optimistic version hoặc locking bảo đảm thứ tự rõ; receipt admission chứa version chính xác, không trộn hai policy. |
| LED-18 | Root accept race hoặc Buyer reaccept ngoài worker; đơn manual độc lập | Atom đã admission giữ managed provenance xuyên attempts/release: canonical firstACTIVE commit một lần dù final actor ngoài worker, H→C atomic nếu còn hold. Không release chỉ vì khác signer. Đơn chưa từng admission báo cáo riêng, không C/H. Ngoại tác có thể tăng C ngoài admission gate, không claim totalRootcap. |
| LED-19 | Agent đổi ví, token/session switch hoặc disconnect/reconnect | Gross key Root-chain-USD_PAR ổn định, quantity key không đổi; không tạo ngân sách mới vì đổi token, ví Agent hay kết nối. |
| LED-20 | Duplicate/out-of-order ACTIVE, terminal và provider events | Idempotent theo canonical history; terminal sau firstACTIVE của worker không release quota. Ghi raw history đúng một lần dù C đã age out. |
| LED-21 | Safe release rồi re-admit sau sửa cap/W hoặc thời gian trôi | Cùng execution record và Atom; attempt mới lưu policy/W/watermark hiện tại, tính new+C+H hiện tại. Không day bucket, không overwrite evidence attempt cũ, không resend khi attempt cũ còn có thể tạo hiệu ứng. |
| LED-22 | Đổi unit hoặc catalog identity trong cửa sổ | Không reset quantity usage; mapping đã review bảo tồn identity hoặc chặn scope bị ảnh hưởng đến khi reconcile xong. Client không đổi unitId để lách cap. |
| LED-23 | Callback đầu tiên là FINALIZED/terminal, chưa từng nhận ACTIVE | Rebuild canonical history và provenance để biết Atom đã quản lý từng ACTIVE hay chưa, không lọc theo actor cuối. Nếu có, ghi committed đúng một lần dù đã refund/settled; C theo firstActiveAt, không theo terminal/webhook time. Nếu chưa thì chỉ release khi đủ bằng chứng và mọi attempt cũ vô hiệu. |
| LED-24 | Giữ chỗ chưa xin signer rồi siết cap hoặc pause Agent | Siết cap không đổi snapshot của admission đang held; pause Agent chặn bước ký chưa thực hiện. Pause không hứa thu hồi chữ ký đã cấp; Root revoke là cơ chế quyền on-chain. |
| LED-25 | Proposal đã held nhưng chưa ký, người dùng tắt allowRevision hoặc revoke signer/session | Đọc lại quyền sống ngay trước ký và dừng; snapshot quota không giữ lại quyền đã tắt/thu hồi. Release chỉ sau khi loại trừ mọi attempt cũ còn có thể tạo hiệu ứng. |
| LED-26 | Tăng W 24h→72h→7d hoặc giảm W | Tính lại C từ raw ledger, không reset; H không đổi. Tăng W thiếu history/completeness thì fail closed; giảm W không xóa history để tăng lại sau này. |
| LED-27 | Reorg sâu thay canonical history đã commit | Freeze affected admissions/signing; chuyển record chưa rõ về H, loại orphan khỏi canonical C, rebuild watermark/history; replacement dedup một lần trong lịch sử mới. Chỉ resume sau reconciliation, không đếm hai canonical histories cùng lúc. |
| LED-28 | Retention job khi cap tắt và có held cũ | Giữ raw history ít nhất 7d cộng chain margin, giữ ALL live held không giới hạn tuổi; không cho cleanup tạo lỗ lịch sử cần cho enable/W increase. |
| LED-29 | Reserve tranh với H→C, watermark advance hoặc policy update | Lock/transaction bảo đảm một snapshot nhất quán; không bỏ sót H, không cộng kép H+C, không tính C tại t cũ nhưng H tại trạng thái mới thiếu record. |
| LED-30 | Canonical firstACTIVE theo ba nhánh | NONE dùng AtomCreated(ACTIVE), original dùng OriginalTermsAccepted, revision dùng RevisionAccepted; chỉ nhánh execution được phép mới chạy. Lưu timestamp/blockHash/logIndex đúng chain/Core; receiptData không bị giả định có activatedAt. |

## 10. Test TimePolicy giữa CAEM và ATP v2.4

Oracle on-chain: [ATPTypes](../src/types/ATPTypes.sol) định nghĩa bốn duration; [IntentValidator](../src/core/IntentValidator.sol) kiểm mode, policy hash và lifecycle horizon; [AtomCore](../src/core/AtomCore.sol) đặt deadline theo từng transition; [DelegationManager](../src/delegation/DelegationManager.sol) kiểm duration bounds/session expiry; [ArbitrationCaseManager](../src/resolution/ArbitrationCaseManager.sol) đặt negotiation và award eligibility. Các test có sẵn trong [PolicyConfigV21](../test/config/PolicyConfigV21.t.sol), [AtomCoreLifecycle](../test/core/AtomCoreLifecycle.t.sol), [DelegationManager](../test/delegation/DelegationManager.t.sol) và [ArbitrationCaseManager](../test/arbitration/ArbitrationCaseManager.t.sol) là nguồn regression theo code hiện hành dù một tên file còn chữ V21; chưa chạy lại trong đợt soạn này.

| ID | Trường hợp | Assertion bắt buộc |
|---|---|---|
| TIME-01 | CAEM legacy có thời gian mô tả chung, thiếu bốn duration ATP | Không coi là payload v2.4 hợp lệ; yêu cầu adapter resolve tường minh `acceptanceWindow`, `reacceptanceWindow`, `executionDuration`, `challengeWindow` dưới dạng giây nguyên. Unknown không thành 0 và không tự điền profile mặc định. |
| TIME-02 | Nguồn thương mại, listing và profile mâu thuẫn/thiếu/stale | Mỗi giá trị resolve giữ sourceRefs/hash/version, thời điểm và căn cứ chọn; không ưu tiên im lặng hoặc dùng claim không có nguồn. Model tự đặt sourceBindings=true không vượt kiểm nguồn/quyền. Candidate/profile chỉ là đề xuất tới khi đúng policy đã được chấp thuận áp dụng. |
| TIME-03 | Profile có nguồn nhưng chưa được chọn hoặc chưa được ủy quyền áp dụng | Không tự apply vì profile tồn tại/có nhãn verified; ghi rõ selection và authority. Bổ sung policy không tự nới quyền on-chain. |
| TIME-04 | Profile/rule đã được Root cấp quyền và đơn nằm trong bounds | Adapter áp dụng rule xác định, giữ provenance; không mở popup phê duyệt từng đơn chỉ vì nhãn CAUTION/REVIEW_REQUIRED. Nhãn advisory không thay checks quyền/nguồn; ngoài bounds/đổi rule material phải dừng thay vì clamp hoặc ký thay Root. |
| TIME-05 | CAEM pin ATP 2.1 trả advisory PASS | PASS chỉ chứng minh checks của bản đó; không qua readiness v2.4, ABI/hash/timing checks. Adapter phải kiểm lại theo deployment v2.4 đang dùng, không nâng nhãn PASS thành execution authority. |
| TIME-06 | Timestamp bị đưa vào duration hoặc nhầm ms/seconds | Schema tách absolute Unix seconds (`intentDeadline`, `proposalDeadline`, `validUntil`) khỏi relative seconds; không tự nhân/chia 1000 theo phỏng đoán. BigInt/string serialization giữ đúng giá trị và đơn vị. |
| TIME-07 | 0, -1, fraction, exponent, uint64.max, uint64.max+1 và giá trị > Number.MAX_SAFE_INTEGER | Parse integer chính xác bằng BigInt/chuỗi; reject âm/fraction/exponent/overflow trước ABI; không round qua Number. Giá trị trong uint64 vẫn phải qua semantic và cộng horizon overflow checks. |
| TIME-08 | SELLER so với NONE và các field bằng 0 | SELLER yêu cầu acceptanceWindow>0, reacceptanceWindow>0; mọi mode yêu cầu challengeWindow>0; executionDuration=0 hợp lệ. NONE có thể có acceptance/reacceptance=0, không ép quy tắc SELLER lên NONE hay tự bỏ consent Root. |
| TIME-09 | Delegation min/max đúng biên hoặc lệch một giây | Bốn duration phải nằm trong bounds áp dụng; acceptance/reacceptance action=0 bỏ kiểm bound tại manager nhưng validator vẫn kiểm mode. Min execution=0 mới cho delegated zero; min challenge/accept/reaccept của session phải dương; max>=min. |
| TIME-10 | intentDeadline tại T-1/T/T+1 | Chỉ creation tại thời điểm <T được nhận; intent hết hạn không kéo deadline của Atom đã tạo về T. Không tái dùng chữ ký expired bằng đổi field hoặc salt. |
| TIME-11 | SELLER creation và acceptance ở T-1/T/T+1 | AcceptanceDeadline=creation block timestamp+acceptanceWindow. Accept/cancel trước T; từ T chỉ đường timeout/refund phù hợp. Không neo acceptance vào lúc worker admission, MoonPay nạp tiền hay signer ký. |
| TIME-12 | Revision proposal và proposalDeadline tại biên | ReacceptanceDeadline=min(proposal block time+reacceptanceWindow, proposalDeadline). Root proposal phải có deadline tương lai; delegated proposal yêu cầu deadline>=proposal time+full reacceptanceWindow. Test ngưỡng -1/0/+1 và block inclusion trễ hơn preflight: equality ở block cũ không bảo đảm thành công; submit slack phải thuộc rule được cấp quyền. Delegated path không được rút ngắn cửa sổ. |
| TIME-13 | Buyer reaccept tại reacceptanceDeadline-1/=/+1 | Reaccept chỉ trước deadline; timeout bắt đầu từ equality. Proposal chưa ACTIVE; đồng hồ execution bắt đầu khi reaccept thành công, không khi proposal được ký/gửi. |
| TIME-14 | Ba đường firstACTIVE và lead time | NONE neo tại creation, SELLER original neo tại accept, revision neo tại reaccept. executionDeadline=active block time+effective executionDuration; challengeDeadline=executionDeadline+effective challengeWindow. Lead time chỉ map khi nguồn định nghĩa elapsed time từ đúng anchor. |
| TIME-15 | Ngày giao tuyệt đối hoặc business days | Không dùng `dueDate-now` tại checkout làm duration rồi để activation trễ đổi ngày giao. Không tự đổi business days/calendar/timezone thành 86400-second days. Giữ nghĩa thương mại, source và rule chuyển đổi được chấp thuận; thiếu căn cứ thì chưa executable. |
| TIME-16 | Execution/challenge ở T-1/T/T+1 | OpenDispute thuộc `[executionDeadline,challengeDeadline)`; từ challengeDeadline có thể timeout release. Buyer confirmation có thể trước executionDeadline nếu completionMode cho phép: executionDuration không phải thời gian chờ bắt buộc để xác nhận. |
| TIME-17 | Zero execution và claim giao hàng | Zero cho phép mở dispute ngay sau ACTIVE trong EITHER_ROOT; challenge vẫn dương. Event/chứng từ giao hàng không reset execution/challenge; challengeWindow không tự trở thành warranty hay thời gian từ lúc nhận hàng. |
| TIME-18 | Revision thay effective time terms | Chỉ completionMode/executionDuration/challengeWindow/proposalDeadline thuộc RevisionTerms; after reaccept dùng duration mới, giữ initial intent/policy evidence và revision hash. Không đọc initial TimePolicyHash như thể effective time terms chưa đổi, không đổi giá/token/quantity. |
| TIME-19 | DISABLED so với EITHER_ROOT ResolutionPolicy | DISABLED cần negotiationWindow=0 và các hash authority/agreement=0; EITHER_ROOT cần negotiationWindow>0 và hash hợp lệ. Negotiation không nằm trong bốn field TimePolicy, không trộn với Seller quota W. |
| TIME-20 | Lifecycle horizon và overflow sau revision | Kiểm creation `now+acceptance+reacceptance+execution+challenge+negotiation+(EITHER_ROOT?14d:0)<=uint64.max`. Activation/reaccept kiểm lại horizon hiệu lực; overflow revert atomic, pending refund path còn dùng được. Test sát max và vượt 1. |
| TIME-21 | Dispute opening, negotiation và fixed 14d | negotiationDeadline=openedAt+negotiationWindow; awardEligibleAt=negotiationDeadline+1209600. Test T-1/T/T+1; advance trễ không restart 14d. Đây là mốc eligibility, không phải expiry tự release/refund; BUYER_SELLER consensus vẫn có đường hợp lệ sau negotiation theo code. |
| TIME-22 | Không có keeper sau deadline | Chỉ thời gian trôi qua không tự gửi tx/chuyển state. Pending timeout refund, ACTIVE timeout release, DISPUTED timeout chỉ advance; UI không gắn finalized khi thiếu receipt/state. |
| TIME-23 | Session ONE_SHOT/UNTIL_TIMESTAMP/NO_EXPIRY | UNTIL_TIMESTAMP cần future validUntil lúc tạo, inactive ở equality; hai lifetime còn lại yêu cầu validUntil=0 và điều kiện riêng. Hết quyền không xóa nghĩa vụ Atom đã ACTIVE; quota snapshot không kéo dài session/signer validity. |
| TIME-24 | periodSeconds ATP so với rolling W App | Chứng minh budget ATP reset tại fixed `(now-session.createdAt)/periodSeconds`; W App chạy tại finalized canonical watermark. Seller spendValue=0, không có rolling sales enforcement on-chain; không map W vào periodSeconds rồi tuyên bố tương đương. |
| TIME-25 | Clock client/server lệch chain hoặc chain watermark trễ | ATP transaction guards dùng execution block.timestamp; quota dùng t của watermark đủ mới. Recheck gần ký và handle contract expiry tại inclusion; không dùng watermark để hứa giao dịch còn deadline, không kéo deadline vì sponsor/RPC chậm. |
| TIME-26 | Hash/canonical encoding sau resolve timing, profile đổi version | Bốn duration, ResolutionPolicy và revision được encode/hash đúng ABI v2.4; cùng nguồn/input/rule cho output xác định. Profile update tạo assessment mới, không mutate signed terms/hash. Evidence giữ raw nguồn, lựa chọn/default, resolved seconds, hash ký và effective revision để kiểm tra lại. |

## 11. Fault model và test property

Harness điều khiển riêng server/client clock, execution block clock và finalized canonical watermark/completeness/freshness. Fixtures gồm ba W, exact window edges, all-age held, uint64/safe-integer boundaries, tokenRaw/decimals/USD_PAR, liquidity holds và MoonPay funding events. Database dùng isolation/constraint thật. Có thể dừng worker trước/sau reserve, signer, provider submit, ghi hash, provisional receipt, canonical index, H→C commit, policy/watermark update, funding và approve trước create.

Inject có lịch xác định: provider timeout/429/5xx, mất response, RPC stale/mâu thuẫn, index gap, thiếu backfill, watermark stale, duplicate/out-of-order webhook, reorg trước/sau finality đã giả định, nonce replacement, revoke, policy/W update, retention race và native fee spike. Ghi seed/fault schedule để tái hiện; không fuzz tài khoản hoặc tiền production.

Các property cần kiểm tra:

1. Một Atom có một execution record và tối đa một live reservation; commit một lần trong mỗi canonical history. Retry/re-admission/reorg không đếm orphan lẫn replacement, không tạo Atom mới.
2. New admission với cap bật phải thỏa `new+C(t,W)+ALL live H<=cap` tại snapshot atomic. Existing held giữ quota snapshot; siết cap/tăng W có thể làm usage>newcap, chỉ chặn admission mới và không xóa exposure.
3. Unknown hoặc provisional ACTIVE vẫn H mọi tuổi/version; chỉ safe no-effect release hoặc canonical final commit mới đổi trạng thái. H→C atomic, không thiếu/đếm kép.
4. Worker execution đã firstACTIVE không được hoàn quota qua refund/terminal; contribution tự age out đúng `(t-W,t]`, raw history còn giữ theo retention.
5. Đổi timezone, Agent, token, session, cap hoặc W không reset raw ledger/gross USD_PAR quota. Tăng W/bật cap thiếu đủ history hoặc watermark fail closed; cap tắt vẫn ghi và giữ ALL live held.
6. Không có token từ Root bị chi chỉ vì worker có Privy login hoặc quyền trên Agent.
7. Cap tắt không tạo lỗi quota lượng bán; mọi lệnh vẫn chịu session, protocol, inventory, canonical readiness và gas. Atom chưa từng admission báo cáo riêng, không C/H; Atom đã quản lý có external finalizer vẫn commit. Không claim totalRootcap.
8. Hiệu ứng tài sản của thao tác ATP bị revert không tồn tại một phần; trạng thái 7702 upgrade được quan sát riêng với hiệu ứng call.

9. CAEM source/profile/default không tự thành authority. Timing resolved nằm trong quyền đã cấp không xin lại từng đơn; field thiếu, sai units/anchor hoặc ngoài bounds không được clamp/suy diễn để tiếp tục.
10. Protocol deadline, session expiry, fixed spending period, ResolutionPolicy và rolling quota clock được kiểm độc lập. Deep reorg freeze affected admissions/signing tới khi rebuild canonical history và watermark hoàn tất.
11. Privy là execution provider; economic payer chỉ là R hoặc E theo intent/caller. MoonPay/transfer/provider/approval success không thay canonical Atom+escrow payment success; Root không bị nâng code/cấp thêm signer vì SDK shortcut.
12. Liquidity reservations chain-payer-token tách Seller quota H; cùng số tiền không đồng thời available tại R/E/Vault/pending. Retry không tự mint credit hoặc chi twice; refund về R không tự cấp quyền/vốn cho Agent.
13. USD_PAR là tổng danh nghĩa raw18 theo STABLECOIN_PAR_V1 của exact allowlisted tokens trên một chain, không phải marketUSD/fiat hay exact-token spendability. Token/address/decimals switch không mở gross quota thứ hai; migration không tự suy ra cap mới từ cap token cũ.

## 12. Thứ tự thực hiện và release gates

| Gate | Điều kiện để qua | Khi chưa qua |
|---|---|---|
| G0 — duyệt phạm vi | Người dùng kiểm tra kiến trúc và cho bắt đầu nhánh ATP; App được tách thành kế hoạch riêng, chưa sửa code | Chỉ triển khai đúng nhánh đã duyệt; chưa thay đổi App hoặc on-chain. |
| G1 — binding | Core/ABI/token/address/decimals/config/Privy SDK/implementation và capabilities RPC/balance/sponsor/Transfer/Wallet Actions/MoonPay đúng từng chain; pin valuationVersion, CAEM và finality/freshness/history margins | Chưa kích hoạt token/chain/Agent không đủ binding; không dùng ticker hoặc API route khác suy ra hỗ trợ. |
| G2 — quyền, Buyer/Seller & thời gian | AUTH, BUY/SELL và TIME pass; seller integration, resolved TimePolicy/provenance, exact boundaries, source/profile authority và revoke được chứng minh | Không mở mua/bán tự động. |
| G3 — ledger | CAP/LED và properties pass; USD_PAR normalization/migration, managed firstACTIVE, complete/fresh watermark, ALL H, atomic H→C, W backfill, retention/reorg có evidence; liquidity holds được kiểm riêng | Không bật Seller automation dùng ledger chưa hoàn thiện hoặc quảng cáo rolling cap. |
| G4 — sponsorship | GAS-01..10 trên real7702 + Privy TEE/signer/paymaster thật; bằng chứng caller và 0-native | Không tuyên bố Agent gasless sẵn sàng. |
| G5 — payment & Root lifecycle | PAY toàn bộ và GAS-11..17 pass: MoonPay route/funding/reconcile, Privy RPC caller/escrow, nominal balance không double-count, liquidity holds, G grants/revoke/sweep khi R 0 native. Sandbox/on-ramp và ATP testnet evidence tách riêng; mainnet funding cần nghiệm thu route thật, không backend Root signer/Root upgrade | Không coi preview/sandbox là live mainnet; chưa đạt lời hứa người dùng chỉ cần stablecoin trên chain chưa qua gate. |
| G6 — chain và vận hành | Mỗi chain có kết quả riêng; ngân sách/cảnh báo, support runbook và incident recovery được thử | Chain đó giữ disabled; không kế thừa pass từ chain khác. |
| G7 — rollout | Security owner review signer/sponsor/Gas Station; pilot hạn mức nhỏ, rollback và recovery có bằng chứng | Chỉ môi trường thử nghiệm; không tự deploy production. |

Sau G0 mới bổ sung test/code. Chạy test đúng phần thay đổi trước, sau đó contract regression v2.4 và integration liên quan. Không ghi số pass giả định. Evidence nêu commit/chain/deployment/manifest, SDK/capability/method policy, funding intent/provider/transfer identities, R/A/E/G caller và token flows, raw token/decimals/valuation version/USD_PAR, liquidity holds, canonical watermark/firstACTIVE, policy/W/cap/C/H và CAEM source→resolved seconds→ABI/hash/effective revision. Ghi ngày chạy/skip/blocked; một chain pass không chứng nhận đa chain.

## 13. Kết quả review bộ test plan

Tự rà soát khi soạn: Privy execution provider và MoonPay Root funding tách khỏi ATP economic payer; exact-token payment tách nominalUSD; USD_PAR gross cap chung không reset theo token/session. Phân biệt liquidity holds với Seller quota H, managed-Atom provenance với đơn ngoài phạm vi, C theo firstACTIVE và ALL live H; giữ rolling W, retention/reorg, quota migration, CAEM timing, G/native Root gas và Agent real7702. Review thiết kế này được lập trước khi chạy test; không phải chứng nhận thanh toán live/an toàn production.

Các quyết định để người dùng kiểm tra: USD danh nghĩa STABLECOIN_PAR_V1 theo chain, một token/Atom và không auto swap/bridge; gross USD_PAR trước phí, một W/Root-chain và mặc định không cap; canonical firstACTIVE/ALL H, refund không hoàn quota trước khi age out; held giữ snapshot nhưng recheck quyền sống; quota giới hạn scope managed Atoms của worker. Timing profile chỉ áp dụng trong rule đã được chọn/ủy quyền, advisory CAEM PASS không là bằng chứng ATP v2.4 executable. Preview balance/funding không là live readiness.
