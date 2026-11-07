# Tài liệu tích hợp App: Root EOA, Agent 7702 và Seller automation

Ngày: 28/09/2026. **Đặc tả đích; App đã được duyệt bắt đầu triển khai trong chỉ đạo mới nhất.**
ATP baseline/domain `2.4.0`. Không suy endpoint/schema/module đã triển khai chỉ từ đặc tả này.
App ở `C:/Sinera/Sinera App`; đợt đầu có cầu nối ví, TimePolicy, stablecoin, capability read model
và repository funding. Chưa mở worker hoặc tạo ví/giao dịch live. Xem bằng chứng cụ thể tại
[bàn giao App](../../Sinera%20App/docs/backend/AGENT_WALLET_IMPLEMENTATION_2026-09-28.md).
Thứ tự triển khai, gói công việc và nghiệm thu được tách tại
[kế hoạch App riêng](SINERA_APP_AGENT7702_IMPLEMENTATION_PLAN_VI.md).

Đọc cùng [kế hoạch](ATP_EIP7702_UPGRADE_PLAN_VI.md), [test plan](ATP_AGENT7702_TEST_PLAN_VI.md)
và [review](ATP_AGENT7702_PLAN_REVIEW_VI.md).

## 1. Hợp đồng giữa sản phẩm, ví và protocol

Người dùng tạo Root embedded EOA khi onboarding; MoonPay nạp USDT/USDC đúng chain vào Root.
Tạo một embedded wallet khác cho Agent, nâng 7702 chỉ địa chỉ Agent. Agent không là Root.
Gas cho Agent dùng Privy App pays. Gas cho Root dùng native transfer từ Gas Station của Sinera.
Số dư token, quyền chi và ngân sách gas là ba trạng thái độc lập.
Privy là lớp ký/gửi thanh toán từ ví theo quyền, kể cả Root checkout và Agent execution;
ATP payer vẫn là địa chỉ R hoặc E. Không có số dư fiat của user tại Privy chỉ vì UI ghi USD.

Không đưa Root private key, user authorization key hoặc service signer có quyền Root vào backend.
Backend giữ authorization key riêng của signer trên Agent và quyền quỹ gas của ứng dụng.
Privy login, linked wallet, kế hoạch AI được chấp nhận hoặc MoonPay webhook đều không cấp quyền ATP.

### Bảng binding không được thay đổi ngầm

| Trường | Buyer automation | Seller automation |
|---|---|---|
| root | Root của người mua | Root của người bán |
| session.delegate | SessionExecutor | Địa chỉ Agent |
| operator | Địa chỉ Agent trong executor | Không có executor trung gian |
| transaction target | SessionExecutor | AtomCore đã pin |
| method | executeCreate(bytes,uint256) | acceptOriginalWithSession(bytes32,bytes32) |
| actionMask mặc định | BUY_CREATE_AND_ESCROW = 1 | SELL_ACCEPT_ORIGINAL = 2 |
| quyền thêm | Không tự cấp reaccept/completion | SELL_PROPOSE_REVISION = 4, opt-in riêng |
| payer | SessionExecutor | Không phát sinh payer/token debit ở acceptance |
| tiền về sau settlement | Refund về Root Buyer | Seller proceeds về Root Seller |

Cùng Agent có thể giữ hai vai trò nhưng phải lưu session bindings theo (Root,chainId,tokenAddress,role).
Nếu bật USDT và USDC, dùng buyer session/executor riêng mỗi token, seller session cũng riêng mỗi token.
Một A có thể điều phối mọi binding đã cấp; không cần tạo thêm Agent chỉ vì token khác.
Seller terms/listing xác định các token/giá được phép; chọn token trước tạo intent/hash, không sửa Atom sau creation. Không đổi delegate của
session đang có. Tái sử dụng session hợp lệ đúng binding; nếu khác phải có hành động Root cấp
session mới. Đổi service authorization key không đồng nghĩa đổi địa chỉ Agent.

## 2. Manifest cho từng chain và readiness

Manifest dự kiến gồm chainId, RPC/finality policy, protocolVersion, Core/configId,
Vault/DelegationManager/ACM/SessionExecutorFactory cùng ABI/runtime hashes; stablecoin contract
addresses và decimals; Agent implementation/version/code hash; SDK pin; provider support; các
policy/signer ID và chế độ TEE. Pin thêm finality strategy, maxWatermarkAgeSeconds,
maxIndexerLagBlocks, historySafetyMarginSeconds, timeAdapterVersion, CAEM/schema/profile versions.
Các ngưỡng cụ thể phải được chốt theo chain ở G1; thiếu thì readiness=false. Không ghi secret
hoặc authorization có thể dùng lại vào manifest.

USDT/USDC đúng ticker nhưng sai contract/chain không hợp lệ. Không dùng một token address hoặc
kết quả nghiệm thu của chain này cho chain khác. Quyền/7702 deployment state được kiểm tra theo chain.

Readiness trả theo capability, không chỉ một flag tổng:
- rootOwnershipVerified, rootCodeCompatible, rootGasAvailable;
- agentSignerReady, agentCodeVerified, agentSponsorReady;
- buyerSessionReady, buyerExecutorFunded;
- sellerSessionReady, sellerAcceptEnabled, sellerRevisionEnabled;
- timePolicyAdapterReady, quotaHistoryReady, canonicalWatermarkReady;
- privyWalletRpcReady, walletBalanceReadReady, moonPayRouteReady;
- ledgerReady, reconciliationReady, deploymentVerified.

Tách capability khỏi providerReady chung. transferApiReady, swapRouteReady, bridgeRouteReady và
accountsApiReady là capability riêng, không phải điều kiện bắt buộc của đường ATP qua wallet RPC.
MoonPay readiness gắn route thực (region/providerCurrencyCode/chain/token/recipient), không chỉ family EVM.

Đây là field đề xuất. Giữ activation fail-closed hiện có tới khi có đủ evidence, không hardcode true
chỉ vì tạo ví hoặc bật toggle provider. Dữ liệu runtime không được biến login thành spending authority.

Cả rootBuyer và rootSeller có code phải có proof theo ATP v2.4 khi tạo Atom với EITHER_ROOT.
MVP tự động chỉ chạy khi hai Root code-free; nếu không, trả `ROOT_PROOF_REQUIRED`/compatibility reason
và không ký. Không clear code, đổi Root, cho Agent ký proof thay Root hoặc tắt dispute mode.
Đối với Seller accept trên Atom đã tạo, kiểm tra lifecycle/session tương ứng; admission proof đã xảy ra
ở creation. Không tuyên bố Seller session xóa yêu cầu proof lúc Buyer tạo đơn mới.

## 3. Onboarding và cấp quyền

1. Tạo R embedded EOA, xác minh ownership ở backend. Giữ quyền Root trong phiên người dùng.
2. Tạo A riêng. Chặn A và mọi ví có additional signer khỏi Root candidates, kể cả signer
   không thuộc Sinera. Đối chiếu dữ liệu provider hiện tại, không chỉ cờ lưu sẵn trong UI.
3. Pin policy signer cho A; owner cấp signer đúng scope. Chuẩn bị 7702 bằng provider đã kiểm chứng.
   Onboarding ví là implementation cần làm: auth hiện có không chứng minh create-on-login đã bật.
4. Để mua: với từng token được bật, Root tạo buyer session trỏ executor dự đoán, deploy qua factory,
   bind operator=A và token/session; funding R→E bằng hành động Root hợp lệ qua Privy.
   Không tạo/cấp vốn binding thứ hai nếu user chỉ bật một token; không mở rộng quyền vì USD gộp.
5. Để bán: Root cấp seller session trỏ A theo từng token, default actionMask=2; giá sàn/scope/time bounds phải hợp lệ.
   Quyền revision=4 là opt-in riêng; không tự cộng vào quyền accept.
6. Gas Station cấp gas cho các bước Root. Không bật native sponsorship/batching của Privy trên R.
7. Xác nhận receipts/finality và readback binding. Sau đó mới bật worker cho capability đã sẵn sàng.

Không buộc user cấp lại mỗi đơn đã nằm trong quyền đang còn hiệu lực. Chưa có session, hết hạn
hoặc thay scope vẫn cần quyền Root tương ứng; tự nâng 7702 không thay được bước đó.

Seller session mới mặc định UNTIL_TIMESTAMP, expiry được Root chấp thuận; builder phải validate
minGrossValue>0, maxPerAtom, minUnitPrice khi quantity cần unit floor và toàn bộ scope/time bounds.
Không map rolling cap null sang lifetime NO_EXPIRY hoặc mọi ATP bound=0. NO_EXPIRY chỉ khi Root chọn
riêng và thỏa _validateTerms, gồm profile/scope và các period bounds bắt buộc của protocol.
Các trường maxPerPeriod/periodSeconds nếu dùng phải thành cặp hợp lệ; không trình bày chúng là sales cap.
PUT seller-policy chỉ đổi quota/cấu hình automation của App, không cấp hoặc thay quyền ATP;
thay ATP authority luôn là session action riêng từ Root.

Bản đầu không hỗ trợ tự mint/increaseInventory thay Root, buyer reaccept/completion, cancel hoặc
dispute qua Seller session. Không gán ISSUER_ROLE/admin cho Agent để làm đầy những phần thiếu.

## 4. Worker mua và bán

### Mua

Worker chỉ nhận operation/occurrence ID, tự lấy nguồn đã xác minh và dựng intent/TimePolicy/AssetPolicy/
ResolutionPolicy. Kiểm tra signer, session scope, executor/token balance, chain/config/fee, cả hai Root.
Encode đúng createAndEscrowWithSession tám tham số trong coreCall; payer=E, rootBuyer/refund=R.
approvalAmount=grossValue; executor tự approve đúng Vault, gọi Core và reset allowance.
Gửi qua A với sponsor sau simulation phù hợp code7702; kiểm inner success, Core events, escrow/token delta.

### Bán

Nhận atomId và binding bán; kiểm Root Seller, session, trạng thái/deadline, scope, giá sàn, inventory.
Mặc định chỉ acceptOriginalWithSession. Nếu propose được cấp, dựng đúng RevisionTerms; không nhận
giá/quantity/recipient mới do model đề xuất. Proposal không thay Buyer reaccept.

Nguồn quota và calldata không lấy từ client/model:
- AtomCreated của đúng Core cung cấp Root/token/gross; AtomPolicySnapshot cung cấp objectRef/quantity/policy hashes.
- receiptData, atomStatus và escrowOf kiểm tra lại state/config/parties/quantity/deposit theo ABI đã pin.
- TimePolicy gốc lấy từ creation transaction/read model đã đối chiếu hash. Sau revision, dựng lại
  RevisionTerms đã được chấp nhận từ transaction/event/hash; không coi hash TimePolicy gốc là các duration hiệu lực mới.
- Unit quantity phải có mapping listing/object đáng tin, khớp hash/quantity convention; không suy từ tên sản phẩm.
- Dữ liệu không đầy đủ hoặc mâu thuẫn: không ký. read model là dữ liệu tái dựng, không phải quyền mới.

Giữ quota App nếu có trước khi xin signer (vẫn ghi usage khi cap tắt). Dựng target=Core,
value=0 và method đúng session. Khoản tiền hàng không đi qua A; tiền bán vẫn về Root.
Xác nhận state/event thực tế, không dùng nhãn thành công của provider làm xác nhận ATP.

## 4A. Điều phối nạp tiền và thanh toán qua Privy

### 4A.1 Trách nhiệm và ma trận khả năng

| Lớp | Trách nhiệm | Không suy ra từ khả năng đó |
|---|---|---|
| MoonPay on-ramp | Thu fiat, mua crypto, gửi tới Root backend đã xác minh | Chưa cấp ATP session, chưa tạo Order, chưa escrow |
| Privy embedded wallet/RPC | Tạo ví, thực hiện chữ ký theo quyền, gửi calldata EVM | Không đổi payer/Root hoặc tự cấp quyền worker |
| Privy wallet-balance | Đọc token balance/raw values theo chain | USD display không là canonical amount để escrow |
| Privy App-pays | Paymaster tài trợ Agent theo chain/config | Không trả tiền hàng và không mặc nhiên áp được cho Root EOA |
| Privy Transfer/Swap/Bridge | Tiện ích xử lý chuyển đổi trên route được hỗ trợ | Không thay Core.createAndEscrow; không suy từ EVM support sang mọi route |
| ATP Core/Vault | Kiểm intent/session/caller, tạo Atom và kéo exact token vào escrow | ERC20 transfer hoặc provider success riêng không đủ |

MVP chọn **embedded wallets + wallet RPC + wallet balance API**. Privy Accounts là primitive riêng
hiện gated; không cần chuyển user sang Accounts để gộp USDT/USDC theo chain trong App.
Privy wallet balance API công bố bsc/bsc_testnet. Named asset có thể không có canonical deployment
trên chain: map tên token sang đúng địa chỉ ATP allowlist hoặc query custom contract address.
Custom-token balance query không hỗ trợ include_currency; dùng raw values và basis App đã chọn.
Không tự gắn ticker USDC lên arbitrary token hoặc dùng display_values để tính giao dịch.

BSC chưa nằm trong danh sách Transfer API tại lần đọc này; vẫn dùng Privy EVM RPC cho calls ATP.
Pin riêng chain RPC, signer, sponsorship, balance endpoints và deployment. Chưa chứng minh runtime
thì readiness capability đó false, không kết luận toàn bộ EVM không được hỗ trợ.

### 4A.2 Nạp Root qua MoonPay

1. Backend xác thực user/Root; tạo funding intent với chainId, tokenAddress, decimals,
   providerCurrencyCode và recipient R đã pin. UI “EVM” không đủ để xác định chain nạp.
2. Kiểm route/provider availability cho đúng token/chain và region hiện tại; trả launch URL/widget
   do provider adapter tạo với destination bị ràng buộc. Không nhận override recipient từ model/client.
3. Lưu funding ID/idempotency và expected asset/network. Provider completed chỉ chuyển sang reconciling.
4. Đối soát crypto delivery: đúng chain/token/destination/actual amount, canonical receipt/finality.
   Mức fiat nhập không bằng grossValue token sau phí; không ghi có từ số tiền người dùng nhập.
5. Cập nhật Root confirmed balance; chỉ sau đó mới báo tiền sẵn tại Root. Agent-ready còn cần
   allocation tại E, session và gas. Duplicate/out-of-order webhooks không credit hai lần.
6. Nếu receipt, amount hoặc mapping chưa rõ: giữ pending/needs_review; không fake balance hoặc tạo Atom.
   Đơn crypto on-ramp và Order thương mại là hai ID/trạng thái riêng, không nhập chung.

Nếu dùng Privy useFundWallet, pin SDK và truyền explicit chain/asset/amount/Root cùng MoonPay
provider; không để asset mặc định native-currency hoặc callback onUserExited quyết định funding thành công.
Tài liệu hiện đánh dấu hook này legacy và không hỗ trợ testnet. Chọn launch adapter tương thích
SDK/MoonPay đã pin; sandbox funding kiểm riêng với ATP testnet dùng token thử nghiệm được duyệt.
Không giả lập nạp thẻ thật vào BSC97 rồi gọi đó là bằng chứng on-ramp production.

Nguồn App có sẵn funding intent/policy giúp ràng buộc destination/asset/network; triển khai tiếp
repository/launch provider/runtime wiring. MoonPay completed/Privy balance callback không tự cấp quyền ký.

### 4A.3 Checkout do người dùng

1. App resolve Order draft với giá/token Seller cho phép, chain/Core/config và payer=R.
2. Kiểm số dư đúng token tại R và liquidity holds; thiếu thì nạp đúng token hoặc chọn phương án khác
   đã được Seller cho phép **trước ký intent**. Không giả định tổng USD đủ là token đủ.
3. Gas Station cấp native cần thiết cho R; người dùng chấp thuận qua Privy client.
4. Qua coordinator Root theo (chainId,R), serialize chuỗi phụ thuộc approve0 nếu cần → approve
   → create/reconcile cho cùng (R,token,Vault). Giữ liquidity không ngăn hai tab ghi đè allowance.
   Gửi ERC20 approve tới Vault nếu cần theo token adapter; chờ receipt và đọc lại allowance.
   Approve success chưa phải Order paid; không tự unlimited-approve để tránh phối hợp.
5. Privy gửi Core.createAndEscrow từ R với exact calldata/value; không đổi actual caller sang server G.
6. Chỉ ghi đã escrow khi AtomCreated + escrow record/token amount/payer đúng và đạt finality.
   State PENDING_ACCEPTANCE là đã escrow/chờ Seller, không ghi ACTIVE hoặc settled.

Root đường này dùng standard EVM RPC với sponsor=false rõ ràng trong SDK đã pin.
Không bật batch/native7702 sponsorship, không gọi Wallet Actions có opportunistic sponsorship
trên R. Gas Station cũng có thể gửi G→R qua Privy treasury wallet; signer G tách R/A,
chỉ chi native theo grant policy; G phải có native cho grant và gas của chính G.

### 4A.4 Checkout do Agent

1. Root đã chấp thuận policy/session, tạo E theo token và cấp vốn R→E qua Privy.
2. Worker chọn một token Seller cho phép, một funded E/session tương ứng; giữ liquidity cho intentSalt/
   occurrence ổn định, kiểm scope/fee/TimePolicy. Nạp Root không tự chuyển thành vốn E.
3. Gửi executeCreate từ A qua Privy RPC, sponsor=true với App-pays đã được kiểm chứng.
4. E approve Vault, Core tạo Atom, Vault pull từ E, E reset allowance trong cùng execution.
5. Reconcile cả outer UserOp/tx và inner Core/Vault. Privy gửi thành công hoặc outer receipt thành công
   chưa đủ. Không dùng /transfer tới Vault hoặc chia một đơn thành hai Atom để dùng hai tokens.
6. Refund ATP về R; tái phân bổ vào E cần hành động Root hợp lệ. Không tự thêm signer Root để “auto refill”.

Một funding transfer và transaction tạo Atom là hai bước riêng; không hứa rollback cross-transaction.
Fund xong nhưng create fail thì tiền vẫn ở payer tương ứng; reconcile/sweep theo quyền,
không đánh dấu đã chi hoặc tự tạo intentSalt mới. Agent execution không cần popup từng đơn đã đủ quyền/vốn.

### 4A.5 USD tổng hợp, nguồn tiền khả dụng và liquidity holds

UI có một số USD quy ước cho chain đang chọn, chi tiết USDT/USDC mở rộng. Basis STABLECOIN_PAR_V1
giống quota tại5.1: 1 token allowlisted =1 USD quy ước, không là giá thị trường/fiat/redemption guarantee.
Hiển thị basis rõ bằng nhãn trợ giúp; market USD từ provider nếu dùng phải có label/timestamp riêng.
Testnet không trình bày như USD thật. Round2 chỉ ở UI, không dùng số đã round cho checks/ledger.

Read model nội bộ tối thiểu:
- key=(chainId,walletAddress,tokenAddress), rawBalance, decimals, canonical observation;
- ownership/root, placement ROOT_AVAILABLE hoặc AGENT_ALLOCATED, session/executor binding;
- pending/inflight liquidity holds và funding state; escrow riêng theo Atom, không là tiền khả dụng.

Dùng số dư raw tại ví và canonical RPC để xác minh thực thi; Privy balance API phục vụ read model/UI,
không thay ATP readback hoặc simulation. Đọc hợp nhất một khoản chuyển R→E ở snapshot nhất quán,
không cộng balance cũ ở R với balance mới ở E. Tiền escrow/bridge pending không cộng vào available.
Tổng Root+E có thể là tổng tiền chưa escrow của tài khoản, nhưng mỗi checkout chỉ dùng tiền tại đúng payer.

Liquidity reservation là cơ chế chống hai lệnh cùng tiêu một số dư, **khác Seller sales quota H**.
Key theo chain/payer/token; availableRaw=confirmed balance trừ mọi live pending-outflow hold.
Funding R→E, human checkout và Agent create đều phải serialize/check nguồn đúng ví; UNKNOWN giữ hold
tới reconcile. Khi canonical debit được tính vào balance snapshot, retire hold atomic để không trừ hai lần.
Một pending transfer không làm source và destination cùng có available cho cùng khoản tiền.

### 4A.6 Phạm vi chuyển đổi

MVP tự chọn một token đã đủ vốn và được Seller cho phép; ví dụ 100 USDT hoặc 100 USDC là hai
phương án thương mại được cấu hình, không phải quyền tự sửa giá/token. 40USDT+60USDC không đáp ứng
đơn100USDC nếu chưa đổi/nạp thêm. UI đưa hành động nạp/cấp vốn token cần dùng với chain rõ.

Swap/bridge qua Privy có thể thêm sau khi route được nghiệm thu: authorization riêng, quoted exact
destination amount, phí/slippage/max source spend, recipient/chain và finality được pin.
BUY_CREATE_AND_ESCROW và SessionExecutor hiện tại không cho arbitrary swap/bridge. Không auto đổi
Root sang7702 hoặc tự thêm service signer chỉ để Wallet Actions chạy. Không lấy việc provider hỗ trợ
route làm bằng chứng user đã cấp quyền chi trên route đó.

## 5. Hạn mức bán theo cửa sổ trượt và DTO dự kiến

Mặc định hai loại cap đều tắt. Đây là giới hạn admission cho **đơn automation qua worker Sinera**.
Atom thuộc phạm vi quản lý từ admission đầu và giữ provenance đó qua các attempts, kể cả sau safe release.
Mọi canonical firstACTIVE của Atom đã quản lý đều commit một lần, dù người hoàn tất là Root accept
hoặc Buyer reaccept bên ngoài worker. Nguồn kế toán thuộc execution identity, không phụ thuộc actor
của event cuối. Đơn manual/external chưa từng admission báo cáo riêng, không cộng C/H.
Worker không cưỡng chế hành động gửi ngoài; một action ngoài trên Atom đã quản lý vẫn có thể tăng C,
chặn admission tiếp theo. Không gọi policy này là trần mọi doanh số Root. Seller spendValue=0 nên không dùng maxPerPeriod/
lifetimeCap của DelegationManager cho sales cap.

### 5.1 Cấu hình

DTO là thiết kế chưa triển khai; thay DTO calendar-day của bản kế hoạch trước:

```ts
type PositiveRawAmount = string; // số nguyên >0, BigInt/NUMERIC chính xác
type SellerAutomationPolicy = {
  root: string;                 // server kiểm ownership
  chainId: number;
  version: number;              // optimistic concurrency
  enabled: boolean;             // pause độc lập cap
  allowRevision: boolean;       // còn cần quyền ATP/signer tương ứng
  accountingMode: "ROLLING_ACTIVE";
  windowSeconds: 86400 | 259200 | 604800; // 24h, 72h, 7d; chung Root-chain
  grossCurrency: "USD_PAR";
  valuationBasis: "STABLECOIN_PAR_V1";
  maxGrossUsdPerWindow: PositiveRawAmount | null; // raw USD_PAR scale18
  tokenSetVersion: string;       // server pin allowlisted USDT/USDC addresses/decimals
  quantityLimits: Array<{
    objectRef: string;
    quantityUnitId: string;
    maxQuantityPerWindow: PositiveRawAmount | null;
  }>;
};
```

Cấu hình mới: enabled theo lựa chọn bật Agent, allowRevision=false, maxGrossUsdPerWindow=null, quantityLimits=[].
windowSeconds mặc định hiển thị 86400 khi mở phần cài đặt; **không tự tạo rule hoặc bật cap**.
Gross null/quantity không có rule hoặc null = unlimited; 0 không là unlimited hoặc pause.
Từ chối âm, decimal raw, exponent, overflow, duplicate quantity scope và unit chưa xác minh.
UI đổi đơn vị chính xác, không float; 1 USD_PAR =10^18 raw units.
Chưa hỗ trợ custom W hoặc một W khác nhau cho từng rule trong MVP.

Gross scope=(Root,chainId,USD_PAR), **chung USDT và USDC đã allowlist**; quantity scope=(Root,chainId,objectRef,quantityUnitId).
Không thêm token/Agent/session/policyVersion/W vào gross identity để reset quota. Quantity cũng không chứa token.
Không gộp nhiều chain; không tổng quantity của nhiều đơn vị. Gross là token grossValue trước phí,
chuẩn hóa theo nominal1:1, không dùng rate/market USD của provider để revalue history.

Token registry pin chainId/tokenAddress/symbol/decimals/tokenSetVersion đối chiếu ATP allowlist.
Chỉ decimals d trong 0..18; usdParRaw=tokenRaw×10^(18−d), BigInt chính xác và kiểm miền lưu trữ
đã khai báo (USD_PAR raw <=uint256.max). Giữ rawAmount/tokenAddress/decimals/basisVersion gốc trong
mỗi event/hold; không làm tròn giảm từng đơn hoặc cộng raw units khác decimals trực tiếp.
Fake ticker, wrapped token hoặc address khác chưa được phê duyệt không được tự vào USD group,
cũng không được chạy qua worker như một token miễn cap. Token unsupported dừng capability liên quan.
Nếu basis/tokenSet thay đổi, dùng migration kiểm chứng và bảo tồn lịch sử/exposure; đổi version không reset.
Payment-only quantity=0 không bịa đơn vị; chỉ áp quantity cap khi dimension đã định nghĩa.
Mapping của cap đang bật thiếu/sai phải dừng. Đổi unit/catalog cần mapping bảo tồn identity được
review hoặc khóa phần automation liên quan tới khi đối soát xong.

### 5.2 Đồng hồ và công thức

t = timestamp của **fully indexed finalized canonical watermark** theo finality strategy từng chain.
Lưu watermark=(chainId,blockNumber,blockHash,blockTimestamp,indexVersion).
RPC finality không thay bằng chứng index đầy đủ; phải đạt cả hai và ngưỡng freshness/lag của manifest.
Backend clock chỉ kiểm độ mới dịch vụ; không thay t để làm tuổi quota.
Client không cấp t/activeAt/watermark. UI hiển thị “Hạn mức bán tự động trong 24 giờ/72 giờ/7 ngày gần nhất”
và thời điểm dữ liệu đã cập nhật; không hiển thị reset lúc 00:00.

Với mỗi dimension và cap L:

```text
C(t,W) = SUM(amount của COMMITTED với t−W < firstActiveAt <= t)
H      = SUM(amount của ALL live HELD, kể cả SIGNING/SUBMITTED/UNKNOWN/PROPOSAL_PENDING)
admit  ⇔ C(t,W) + H + requestedAmount <= L
```

Biên trái mở: t=firstActiveAt+W thì ra khỏi C. Chỉ dữ liệu canonical qua watermark mới vào C;
ACTIVE chưa final giữ trong H. Không cho record đã committed nhưng firstActiveAt>t rơi khỏi cả C và H:
việc advance watermark và H→C phải xuất bản cùng một snapshot nhất quán cho admission.
Không dùng block arrival time, DB-now, settlement hoặc admittedAt để thay firstActiveAt.
HELD không hết tuổi theo W. Refund sau ACTIVE không trả quota; record chỉ tự hết đóng góp khi ngoài W.
Đơn ACTIVE đã cũ khi index tới vẫn cần lịch sử canonical đầy đủ trước khi chuyển H thành historical
COMMITTED ngoài W. Không xóa record khi age-out.

### 5.3 Nguồn firstACTIVE

| Trường hợp | Event canonical của đúng Core | Mốc |
|---|---|---|
| Acceptance NONE | AtomCreated với state=ACTIVE | Timestamp block creation |
| Seller accept original | OriginalTermsAccepted | Timestamp block accept |
| Buyer accept revision | RevisionAccepted | Timestamp block reaccept |
| Chỉ propose revision | RevisionProposed | Chưa ACTIVE, tiếp tục H |

MVP Seller worker dùng SELLER; NONE trong bảng phục vụ bộ đọc lịch sử ATP dùng chung, không cấp
quyền Seller mới. receiptData/atomStatus không có activatedAt hay toàn bộ deadlines.
Lưu blockHash, txHash, logIndex, canonicality/finality và revision hash liên quan; nếu transaction
gồm nhiều events thì dedup một firstACTIVE cho (chainId,Core,atomId) trong lịch sử canonical.
Không suy activeAt bằng executionDeadline trừ duration gốc vì revision có thể đổi duration.
Callback đầu tiên đã terminal phải dựng lại lịch sử, không đoán terminal luôn pre-ACTIVE.

### 5.4 Transaction giữ quota

Trong owner cell/DB có thẩm quyền, cùng transaction:

1. Xác minh policy version, quyền/binding và index generation/watermark đủ mới, hoàn chỉnh.
2. Lock gross USD_PAR scope chung cả USDT/USDC và quantity scope, không lock gross riêng từng token;
   thứ tự cố định cả khi cap tắt.
3. Upsert unique execution=(chainId,Core,atomId); request trùng trả record hiện có.
4. Tính C theo W hiện hành và toàn bộ H; kiểm tất cả cap bật; reserve cả dimensions.
5. Lưu admittedAt để audit, quota snapshot/version/W, watermark, token raw/decimals + USD_PAR raw/basis,
   quantity/nguồn, action, payload digest. Calldata vẫn dùng original token/grossValue.
6. Commit reservation + durable outbox trước khi worker xin signer.

Một owner cell mỗi Root; đổi cell phải fencing. Reconciler và admission dùng cùng concurrency
protocol để chuyển hold, advance watermark hoặc sửa canonical history không tạo race.
Policy update cũng CAS/lock cùng scope. Retry transaction phải đọc lại version/index generation.
Không cho client sửa ledger, usage, timestamps hoặc Root scope của người khác.

### 5.5 Reservation, sửa policy và retry

```text
HELD -> SIGNING -> SUBMITTED/UNKNOWN -> AWAITING_FINALITY
                                      |-> ACTIVE_FINALIZED -> COMMITTED
                                      |-> PROPOSAL_PENDING -> COMMITTED khi ACTIVE đạt finality
                                      |-> RELEASED khi chắc chắn không có hiệu ứng pre-ACTIVE
```

Chuyển H→COMMITTED atomic. Một Atom chỉ commit một lần trong lịch sử canonical, không tăng lại khi
proposal/accept/event lặp. Proposal giữ H tới Buyer reaccept hoặc kết cục pre-ACTIVE chắc chắn.
UNKNOWN không TTL-release. Chỉ release sau khi chứng minh chưa từng ACTIVE và mọi attempt ký/gửi
đã bị loại trừ khả năng thực thi. Một receipt revert hoặc deadline đã qua chưa đủ tự thân nếu
còn request khác có thể đã tạo hiệu ứng. Worker chết trước signer có thể release khi chứng minh
chưa có signing/submission nào; lease timeout không phải bằng chứng.

Sửa cap/W áp dụng cho **admission mới**. Reservation cũ giữ quota snapshot kể cả chưa ký
(grandfathered). Khi tính C cho admission mới, mọi committed dùng **W hiện hành**, không chia theo
W lúc admit; mọi live hold đều vào H. Snapshot chỉ lưu quyết định quota đã cấp, không giữ quyền sống.
Trước ký kiểm enabled, allowRevision, session/signer revoke/expiry và state/deadline; tắt quyền
chặn công việc chưa ký. Pause không thu hồi chữ ký cũ; cần reconciliation và Root revoke nếu cần.
Siết cap/tăng W/bật cap có thể làm exposure hiện tại vượt cap mới: chặn new admission, không hủy
nghĩa vụ hoặc xóa hold để báo còn quota. UI phải nêu công việc đã được giữ chỗ vẫn có thể hoàn tất.

Nếu đã release chắc chắn và còn action hợp lệ, re-admit cùng execution record, attempt mới,
policy/W và watermark hiện tại; giữ first admittedAt chỉ làm audit. **Không còn dayKey/bucket gốc.**
Không tạo Atom/salt mới để retry, không auto-resubmit chỉ vì W trôi qua. Trước retry phải loại trừ
mọi request cũ còn hiệu lực. Tắt cap vẫn lưu usage/hold; bật lại không reset.

### 5.6 Lịch sử, migration và reorg

Lưu activation/usage raw ít nhất maxSupportedW=604800 + historySafetyMarginSeconds, tính từ
watermark hiện tại; margin bao gồm finality/reorg/backfill của chain. Không prune live holds
theo tuổi. Giữ canonical identity/idempotency/evidence đủ vòng đời Atom, attempts và quy tắc vận hành;
hết hạn cửa sổ query không đồng nghĩa xóa unique operation.

Tăng W/bật cap cần chứng minh history coverage [t−W,t] và đầy đủ mọi live hold. Có khoảng trống thì
quotaHistoryReady=false và khóa admission/ký bị ảnh hưởng tới khi backfill; không coi thiếu dữ liệu là 0.
W đang tắt cap vẫn ghi ledger. Việc đã grandfather không được bỏ qua trạng thái index/reorg chưa rõ.

Nếu có dữ liệu thử nghiệm calendar-day: dừng phần admission/ký liên quan, rebuild raw ACTIVE history
và holds, đối chiếu totals, chuyển policy version rồi mới mở lại. DTO mới từ chối dayBasis/max*PerDay
với migration reason; không đổi tên dữ liệu UTC_ADMISSION thành rolling hoặc âm thầm đổi nghĩa lựa chọn cũ.
Nếu có policy cap token từ thiết kế trước, không tự cộng/max/min các limit để suy cap USD:
đó là thay đổi semantics quyền, cần user chọn version USD mới. Backfill raw amounts thành USD_PAR,
convert mọi live hold và committed history theo basis đã pin, giữ managed identity/evidence.
Reservation cũ giữ quyết định admission và live-auth checks; current USD query tính toàn bộ exposure.
Không chạy đồng thời hai gross ledger cấp budget độc lập. Chưa chuyển xong thì giữ policy cũ có
version rõ hoặc khóa capability, không giả missing maxGrossUsdPerWindow thành unlimited.
Production chưa có implementation policy này theo phạm vi review hiện tại.

Reorg trước finality giữ provisional/H. Reorg sâu sau watermark đóng admission/signing bị ảnh hưởng,
invalidate generation, dựng lại events/timestamps/usage và đưa exposure về H khi hiệu ứng còn chưa rõ.
Giữ orphaned observations để audit; không xóa usage rồi retry. Đối soát xong mới xuất bản watermark mới.

## 5A. Adapter thời gian CAEM → ATP v2.4

### 5A.1 Phân lớp và nguồn

CAEM generic time là ý nghĩa thương mại: notBefore, target, deadline, period, challengeUntil, expiry.
Các string này không phải ABI. Safety request mới hơn có bốn trường *Seconds tương ứng TimePolicy,
nhưng atomizer App 0.4.0 đang pin ATP2.1.0, runtimeVerified=false. Bản supplied cũ 0.2.0 chưa pin,
registry supplied pin1.0.0. Không lấy nhãn protocolValidity:PASS của evaluator hiện tại làm readiness v2.4.

Adapter phải lưu sourceRefs, source version/digest, commercialPolicyVersion đã cấp quyền, nghĩa
đơn vị/anchor, resolved seconds, acceptanceMode, timePolicyHash, profile/evaluator versions.
Đây là sidecar audit, **không thêm field vào ABI/hash struct ATP**. Pin chain/Core/config/domain riêng.
sourceBindings booleans do caller khai báo chưa phải chứng cứ; worker resolve nguồn/ủy quyền thực.

### 5A.2 Chuẩn hóa và kiểm tra

| Field safety request → ATP | Quy tắc |
|---|---|
| acceptanceWindowSeconds → acceptanceWindow | Duration từ creation; >0 khi SELLER |
| reacceptanceWindowSeconds → reacceptanceWindow | Duration từ proposal; >0 khi SELLER |
| executionDurationSeconds → executionDuration | Duration từ ACTIVE; 0 được phép nếu session cho phép |
| challengeWindowSeconds → challengeWindow | Duration từ executionDeadline; luôn >0 |

Quy trình deterministic, trước tạo hash/ký:

1. Resolve nguồn hoặc giá trị mặc định thuộc commercial policy đã được người dùng cấp quyền.
   Không tự lấy recommendation của profile để lấp chỗ trống. Duration và absolute timestamp là kiểu riêng.
2. Chuẩn hóa 24h=86400, 3d=259200, 7d=604800 giây khi nguồn thật sự nghĩa elapsed time.
   Không tự hiểu ngày làm việc/ngày lịch/múi giờ/ngày giao hàng là elapsed seconds.
3. Dùng BigInt/integer chính xác; miền mỗi uint64 là 0..18446744073709551615. Không truyền giá trị
   đã mất độ chính xác qua JavaScript Number. ABI adapter dùng decimal string/BigInt; numeric JSON
   chỉ nhận khi safe integer và không âm, không làm tròn fractional seconds hoặc thiếu→0.
   Schema safety cũ không có uint64 max; bổ sung schema/vector tương thích sau duyệt.
4. Validate acceptanceMode đã xác định, điều kiện zero theo bảng, bốn min/max session áp dụng
   đúng DelegationManager (acceptance/reacceptance kiểm khi giá trị action khác 0).
5. Kiểm riêng ResolutionPolicy: DISABLED yêu cầu negotiationWindow=0; EITHER_ROOT yêu cầu >0
   và các config/proof requirements. Kiểm conservative creation horizon:
   blockTimestamp + acceptance + reacceptance + execution + challenge + negotiation
   + (EITHER_ROOT ? 14 days : 0) <= uint64.max. Kiểm lại activation/revision horizon theo Core.
6. Validate intentDeadline/session.validUntil và proposalDeadline khi có, cùng authority/config/state.
   Dùng canonical latest state cho protocol preflight, khác finalized watermark của quota; simulation
   chỉ là preflight, block thực thi có thể tới muộn và contract vẫn quyết định.
7. Hash đúng bốn fields và giữ nguyên signed intent. Assessment CAEM nằm ngoài payload,
   authorityEffect=NONE. Profile update tạo assessment mới, không sửa term/hash đã ký.

Delivery “trước ngày X” không được map máy móc executionDuration=X−now vì ACTIVE có thể tới muộn.
Giữ deadline tuyệt đối thương mại riêng; chỉ tự động khi có quy tắc được cấp quyền xác định nghĩa
duration/activation phù hợp. notBefore/period không có field tương ứng trong ATP TimePolicy:
nếu cần scheduling, App thực thi theo policy đã cấp; không quảng cáo đó là ràng buộc on-chain.
Challenge không mặc nhiên là bảo hành tính từ ngày thực nhận hàng.

### 5A.3 Mốc runtime, revision và quyền

- Acceptance deadline = createdAt + acceptanceWindow.
- Reacceptance deadline = min(proposedAt + reacceptanceWindow, proposalDeadline).
  Agent propose bắt buộc proposalDeadline >= block thực thi + reacceptanceWindow; preflight cần
  submit slack đã pin/chấp thuận, không dùng equality với block cũ rồi kỳ vọng tx sau vẫn qua.
  Root direct proposal theo Core có thể đặt deadline ngắn hơn; không áp quy tắc Root cho Agent.
- Execution deadline = firstActiveAt + effectiveExecutionDuration.
- Challenge deadline = executionDeadline + effectiveChallengeWindow.
- Dispute interval [executionDeadline,challengeDeadline); confirmation có thể trước executionDeadline.
- Expiry checks dùng <; timeout/award eligibility dùng >=. Đến hạn không tự gửi giao dịch hoặc đổi state.
  EITHER_ROOT awardEligibleAt=disputeOpenedAt+negotiationWindow+14 ngày; advance muộn không restart.
  DISPUTED timeout chỉ advance arbitration, không tự final/refund.

Trước ACTIVE UI chỉ hiển thị duration/công thức; không lấy checkout/expected acceptance/client clock
làm activeAt. Timeline composer là DISPLAY_ONLY/authorityEffect=NONE, không cấp quyền hoặc thay deadline.
Dùng timestamp UTC lưu trữ, local timezone hiển thị có offset rõ; W không phải calendar-day.

Revision được cấp có thể đổi executionDuration/challengeWindow/completionMode, không giá/quantity.
Tạo assessment của proposed terms, đối chiếu session bounds, proposalHash và deadline; chỉ sau Buyer
reaccept mới đổi effective durations và ACTIVE. Không edit candidate để sửa Atom pending on-chain.
MVP không thêm quyền Buyer reaccept vào Agent; mô tả mốc reaccept để reconciler/UI đọc đúng lịch sử.

validUntil là thời hạn sử dụng session, không là hạn kết thúc đơn hay W. Session expired không xóa
Atom đã ACTIVE. periodSeconds là fixed bucket từ session.createdAt; không đổi nó sang rolling.
Người dùng có thể chọn 24h cho nhiều policy nhưng mỗi trường giữ anchor và ý nghĩa riêng.

CAEM HIGH_RISK/CAUTION/REVIEW_REQUIRED là assessment advisory, không tự thêm popup mỗi đơn.
Worker thực thi commercial policy đã được duyệt + session còn hiệu lực. Nếu exact terms đã được
cấp quyền và nằm trong bounds thì Agent tiếp tục; thiếu source, conflict hoặc ngoài quyền phải
dừng phần execution liên quan và giải quyết quyền/điều khoản, không tự nới bounds hay giả source=true.

Nguồn: [schema TimePolicy CAEM](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/assets/schemas/time-policy-safety-request.schema.json>),
[evaluator](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/scripts/evaluate_time_policy_safety.py>),
[authorization reference](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/references/TEMPLATE_AUTHORIZATION_DELEGATION_TIMEPOLICY.md>),
[profile catalog](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-atomizer/TIME_POLICY_SAFETY_PROFILE_CATALOG.md>),
[timeline projection](<C:/Sinera/Sinera App/docs/skills/01_Skills/caem-commit-composer/scripts/project_commit_timeline.py>),
[IntentValidator](../src/core/IntentValidator.sol), [AtomCore](../src/core/AtomCore.sol),
[DelegationManager](../src/delegation/DelegationManager.sol), [ArbitrationCaseManager](../src/resolution/ArbitrationCaseManager.sol).

## 6. Chính sách signer và sponsor

A có quyền tối thiểu theo từng target:
- E đã bind: executeCreate, value=0, exact amount/canonical coreCall.
- Core đã pin: acceptOriginalWithSession; proposeRevisionWithSession chỉ khi opt-in+session có quyền.
- Không cho arbitrary ERC20 transfer, arbitrary approval, Root transaction, signMessage/typedData tùy ý,
  export hoặc arbitrary7702 target. Quy trình upgrade ban đầu riêng và allowlist implementation.
- Không dùng broad wildcard permission chỉ để làm sponsor hoạt động.
- Deny các Wallet Actions transfer/swap/earn/payout không thuộc MVP. Privy kiểm policy theo API method
  riêng; RPC eth_sendTransaction allowlist không bảo vệ một /transfer hoặc /swap call khác.
  Kiểm nguyên tắc deny-by-default thực tế ở G2/G4; không chỉ dựa UI giấu nút hoặc assumption.

Privy policy có thể chỉ decode outer call; inner coreCall phải kiểm bởi worker và E/ATP.
Phải kiểm chứng policy thật khi provider chuyển sponsored request thành authorization/UserOperation;
method names trong SDK, implicit7702 auth, nonce và implementation chưa xác minh đều là release blockers.
Không ghi snippet SDK được đoán là chạy được. Pin SDK và test theo runbook trước implementation.

Trước ký: đọc lại epoch/revoke/expiry/bindings và simulation. State có thể đổi sau preflight;
contract là lớp quyết định cuối, worker phải xử lý revert. Phiên hết quyền không fallback Root signer.
Budget sponsor có trần theo môi trường/user/wallet/action; đây là ngân sách vận hành riêng khỏi rolling sales cap.
App pays không trừ stablecoin người dùng làm gas hoặc sửa fee snapshot ATP.

## 7. Gas Station cho Root

Root fee request tham chiếu server-side actionDraftId, không nhận arbitrary recipient/value từ model.
Backend resolve Root từ ownership/binding và dựng allowlisted Root action, không ký hành động đó thay user.
Grant là native transfer G->R đúng chain qua Privy RPC từ ví treasury riêng. G có native để trả
cả grant và phí giao dịch của G; signer G không được Root authority. Không bật sponsor:true hay
wallet_sendCalls7702 cho R; Root RPC phải explicit sponsor=false, không gọi Wallet Actions tự sponsor.

Tính phần thiếu từ native balance, phí dự kiến các giao dịch liên quan, top-up pending đã ghi và safety
buffer có trần. Model phí theo chain gồm thành phần dữ liệu/L1 nếu áp dụng. Top-up treasury có nonce,
idempotency và reconciliation riêng. Đối soát grant trước khi yêu cầu Root gửi action.

Kiểm token balance chỉ cho hành động thật sự chi token. Revoke/reclaim, accept Seller hoặc thao tác
bảo vệ quyền không bị chặn chỉ vì Root có 0 USDT/USDC. Ngân sách dự phòng cho revoke và cảnh báo khẩn cấp.
User sở hữu native đã nhận; không thể cấm họ chuyển đi. Không auto-refill chỉ từ balance thấp hoặc
đánh đồng user hủy action với mất tiền cần tự hoàn lại. Hạn mức grant là chống lạm dụng quỹ App.

Khi có phí mạng nhưng chưa có quyền Root, vẫn cần user ký. Khi grant fail/treasury depleted,
trả trạng thái dịch vụ chờ/lỗi; không tự swap stablecoin hoặc chuyển sang yêu cầu nạp BNB.

## 8. Idempotency, nonce và đối soát

Buyer occurrence ID + intentSalt phải ổn định; Seller identity=(chainId,Core,atomId).
Provider request/reference ID được lưu trước send nếu API hỗ trợ. Gắn payload hash, chain,
session, signer-policy version, account/delegate code, observed block, fee mode, attempts.
Không lưu log private key, authorization secret hoặc chữ ký có thể phát lại.

Một submission coordinator theo (chainId,A) cho cả mua và bán; user thao tác ngoài App vẫn có
thể đổi nonce. Kết quả chưa rõ phải R4: tra provider, UserOp/transaction/nonce, Core state/events,
escrow và finality. Không tạo salt/operation khác để “retry” cùng lần mua.
Root có coordinator riêng (chainId,R) cho các hành động App do user ký, với dependency lock
token/spender cho chuỗi approve0/approve/create đến khi có kết luận hoặc recovery an toàn.
Không chỉ serialize từng RPC rồi cho hai checkout xen kẽ approve. Khi user giao dịch ngoài App,
đọc lại nonce/allowance và reconcile; không hứa khóa được ví bên ngoài. Root revoke/khẩn cấp cần
đường ưu tiên có user authorization và đối soát lệnh đang chờ, không tự sửa nonce/ủy quyền để bỏ qua.
Outer receipt success không đủ; UserOp/call có thể fail. Không auto-unsponsored resend.

Reorg: theo dõi block hash và finality window; chưa final giữ provisional/held.
Nếu reorg sâu sau mức finality đã chốt, freeze affected scope và chạy recovery có audit trail;
không tiếp tục ký dựa ledger lệch hoặc tự xóa usage. Provider outage chỉ ảnh hưởng availability,
không mở rộng session hoặc bỏ checks.

## 9. API và read model dự kiến

Tên route dưới đây là đề xuất cần gắn vào conventions hiện tại của App, chưa tồn tại:
| Trách nhiệm | Đề xuất |
|---|---|
| Readiness/bindings | Mở rộng GET /me/ai-wallet theo capability, không expose keys |
| Setup draft | POST /me/agent/setup-drafts, lưu hành động Root cần người dùng ký |
| Policy Seller | GET/PUT /me/agent/seller-policy, auth ownership + expectedVersion |
| Buyer occurrence | POST /agent/buy-occurrences, xác thực intent/dedup, không raw calldata |
| Seller occurrence | POST /agent/sell-occurrences, atomId+action, server derive economics |
| Status/reconciliation | GET /agent/operations/{id}, user chỉ đọc operation của mình |
| Root gas request | POST /me/root-gas-grants, actionDraftId, quota/budget/idempotency phía server |

Không cho client nhập activeAt/watermark/held/used hoặc mutate ledger. UI có trạng thái riêng:
not_authorized, needs_funding, sponsor_unavailable, root_gas_pending, rolling_limit_reached,
time_policy_unresolved, time_policy_out_of_bounds, quota_history_not_ready, canonical_index_stale,
root_proof_required, signing, submitted, unknown, confirmed, failed.
Rolling-limit là preflight outcome, không phải trạng thái ATP hoặc tự động reject/cancel đơn.

Fee evidence nên có `gasMode=privy_paymaster|app_native_grant` cùng grant/receipt references.
Không suy feeSponsored chỉ từ request sponsor=true; App grant không được gắn nhãn paymaster receipt.
Human Root checkout vẫn approve/create riêng khi cần allowance; không quảng cáo batching chưa có.
Product UI dùng thuật ngữ Order theo conventions App; Atom/ABI chỉ dùng trong tài liệu và logs kỹ thuật.

## 10. Bản đồ thay đổi sau duyệt

| Phần hiện có | Thay đổi dự kiến |
|---|---|
| sinera-account-settings-routes.ts / sinera-ai-wallet.ts / sinera-atp-readiness.ts | Capability readiness và setup thực, giữ fail-closed đến khi đủ evidence |
| sinera-root-eligibility.ts + Privy reconciliation | Chặn Root có service signer/Agent; đối chiếu ownership và code chain |
| sinera-ai-planner-policy.ts / execution bridge | Worker dựng calldata, không để model ký/gửi trực tiếp |
| Buyer worker/executor adapter | Bind session/E/A mỗi chain/token, exact-token funds/liquidity holds, Privy RPC và stable intentSalt |
| Seller worker/adapter mới | Direct delegate=A, action bits2/4, price/time checks và quota |
| DB/migration mới | USD_PAR chung tokens + raw evidence, liquidity holds riêng, canonical history, atomic quotas/outbox/fencing/RLS |
| Gas Station mới | Privy treasury wallet grants, native fee estimation, abuse limits, reconciliation |
| Funding runtime + balance adapter | Nối repository/launch provider, MoonPay signed destination, raw chain/address balances và webhook reconciliation |
| Frontend balance/checkout/Agent settings | USD_PAR+chain, token details, Root/allocated/escrow distinct, exact-token funding và optional USD cap |
| CAEM adapter/conformance | Chuẩn hóa source/unit/anchor, integer/horizon/session bounds, revision read model; pin2.4 qua TIME vectors |
| QD-26/27, IF-070/071, D-10, runbook/security review | Một Agent hai bindings; sponsorAgent và GasStationRoot; mở Seller có điều kiện |

Không port legacy sellerConfirmFor/managed private key/ORINA action bit. Không sửa Core/DelegationManager/
SessionExecutor hoặc thêm unlimited approval trong phạm vi được đề xuất.

## 10A. Hiện trạng App được đối chiếu, chưa là luồng live

- Frontend auth-flow.tsx đang createOnLogin off; auth integration không đồng nghĩa embedded wallet đã tự tạo.
- balance.ts dùng preview fixture/null; balance-actions.ts tạo ví/nạp/rút/phân bổ là in-memory preview.
- Read model hiện còn family evm/solana và token symbol. Live adapter phải dùng chainId/CAIP-2,
  wallet address, token contract và decimals; một địa chỉ EVM không là số dư chung nhiều chain.
- POST /funding/sessions có gate repository/launch provider; runtime-dependencies chưa nối hai dependency đó.
  Funding policy có kiểm asset/network/destination và completed→reconciling đúng hướng để tái dùng.
- Vendor runbook đã chọn Privy /wallets/{id}/rpc eth_sendTransaction cho executor; không phụ thuộc Transfer API.

Nguồn local: [auth flow](<C:/Sinera/Sinera App/Frontend/sinera-app/src/services/auth-flow.tsx>),
[balance](<C:/Sinera/Sinera App/Frontend/sinera-app/src/services/balance.ts>),
[balance actions](<C:/Sinera/Sinera App/Frontend/sinera-app/src/features/balance/balance-actions.ts>),
[funding routes](<C:/Sinera/Sinera App/supabase/functions/server/sinera-v1.ts>),
[funding policy](<C:/Sinera/Sinera App/supabase/functions/server/sinera-funding-policy.ts>),
[runtime dependencies](<C:/Sinera/Sinera App/supabase/functions/server/sinera-runtime-dependencies.ts>).

## 11. Definition of done và nguồn

Thứ tự P0..P6 theo master; gates G0..G7 và các case theo [test plan](ATP_AGENT7702_TEST_PLAN_VI.md).
Tối thiểu: real7702 A0native buy/sell đúng caller; Root0native setup/revoke/reclaim chạy bằng GasStation;
capdefaultoff; rolling quota atomic, chính xác biên W/history/watermark/reorg; CAEM→ATP TIME vectors
và negative auth/scope/nonce/unknown pass. PAY suite chứng minh MoonPay exact-route reconciliation,
Privy RPC checkout thực, đồng thời USDT/USDC không vượt shared USD cap, liquidity hold và refund allocation.
Mỗi chain có evidence riêng. Bật feature theo capability; kill switch không thay thế revokeRoot.
Mọi production credentials/billing/deployment cần quy trình triển khai riêng sau lượt review người dùng.

Nguồn code: [AtomCore](../src/core/AtomCore.sol), [DelegationManager](../src/delegation/DelegationManager.sol),
[SessionExecutor](../src/delegation/SessionExecutor.sol), [ATPTypes](../src/types/ATPTypes.sol).
Nguồn App: [SNR-10.1](<C:/Sinera/Sinera App/docs/specs/SNR-10.1-delegation-ai-caem-concrete-execution-contract.md>),
[SNR-14.9](<C:/Sinera/Sinera App/docs/specs/SNR-14.9-i8-delegation-sessionexecutor-atp-deployed-interface-freeze-contract.md>),
[runbook](<C:/Sinera/Sinera App/docs/backend/runbooks/PRIVY_VENDOR_RUNBOOK_2026-09-27.md>).
Nguồn provider đọc lại ngày 28/09/2026:
[EVM networks](https://docs.privy.io/basics/react/advanced/configuring-evm-networks),
[wallet transaction](https://docs.privy.io/wallets/using-wallets/ethereum/send-a-transaction),
[wallet balance](https://docs.privy.io/wallets/gas-and-asset-management/assets/fetch-balance),
[Wallet Actions/policies](https://docs.privy.io/wallets/actions/overview),
[Transfer routes](https://docs.privy.io/wallets/actions/transfer/overview),
[Privy EVM funding legacy](https://docs.privy.io/wallets/funding/legacy/evm),
[MoonPay on-ramp](https://dev.moonpay.com/widget/on-ramp/overview),
[signers](https://docs.privy.io/wallets/using-wallets/signers/overview),
[gas](https://docs.privy.io/wallets/gas-and-asset-management/gas/overview),
[setup](https://docs.privy.io/wallets/gas-and-asset-management/gas/setup),
[EIP-7702](https://eips.ethereum.org/EIPS/eip-7702).
