# ATP 2.4: khả năng runtime cho CAEM Agent và backend automation

Ngày kiểm tra: 2026-10-08. Phạm vi: đọc trực tiếp Solidity hiện tại và tài liệu CAEM hiện tại; không gọi chain, ký, broadcast hoặc thay đổi source/runtime. Báo cáo này phân biệt khả năng hợp đồng, việc backend cần thực hiện và giới hạn thực sự của API. Không đánh đồng việc chưa thấy một tài liệu với việc nghiệp vụ không tồn tại.

## 1. Kết luận theo cách vận hành đã được làm rõ

**ATP hiện tại hỗ trợ mô hình CAEM Agent lập kế hoạch rồi tạo các Atom độc lập theo từng lần mua, kỳ subscription, milestone hoặc điều khoản thanh toán.** Không cần đưa toàn bộ subscription, hợp đồng ba ngày hay nhiều đối tác vào một Atom. Một root có thể cấp trước session mua có giới hạn; agent materialize từng Atom khi đến kỳ và có đủ dữ liệu, vốn và consent của phía còn lại. `createAndEscrowWithSession` đã kiểm tra quyền buyer, tiêu ngân sách và escrow trong cùng giao dịch. [AtomCore:199](C:/Sinera/ATP/src/core/AtomCore.sol:199), [DelegationManager:133](C:/Sinera/ATP/src/delegation/DelegationManager.sol:133), [DelegationManager:225](C:/Sinera/ATP/src/delegation/DelegationManager.sol:225).

Vì vậy, lịch hàng tháng, liên kết giữa các milestone, phân bổ nhiều nhà cung cấp và quyết định khi nào materialize là **công việc điều phối của ứng dụng**; sự tồn tại của chúng không tự tạo ra nhu cầu sửa AtomCore. Giới hạn hợp đồng chỉ trở thành blocker nếu sản phẩm hứa những bảo đảm mạnh hơn, chẳng hạn tự trích tiền từ ví root chỉ bằng ATP session, ràng buộc tháng lịch trên chain, bắt buộc dependency/oracle trước khi release, nhiều người nhận tiền trong một Atom hoặc thanh toán từng phần nhiều lần từ cùng escrow. Các bảo đảm đó không có trong entrypoint hiện tại. [ATPTypes:109](C:/Sinera/ATP/src/types/ATPTypes.sol:109), [SessionExecutor:99](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:99), [AtomCore:349](C:/Sinera/ATP/src/core/AtomCore.sol:349), [AtomCore:480](C:/Sinera/ATP/src/core/AtomCore.sol:480).

Tài liệu CAEM hiện tại nhất quán với hướng này: standing subscription materialize theo kỳ; milestone có finality độc lập; quan hệ `REQUIRES`/`MATERIALIZES_AFTER` được ứng dụng kiểm tra. `authorityEffect=NONE` của output planner không phủ nhận khả năng người dùng **cấp quyền on-chain riêng** cho execution service. Đừng đọc câu “không pre-create chuỗi tương lai vô hạn” thành cấm session `NO_EXPIRY` có budget/scope. [subscription profile:7](C:/Sinera/SINERA-DOC/Skill/caem-atomizer/references/08_subscription_saas.md:7), [services profile:16](C:/Sinera/SINERA-DOC/Skill/caem-atomizer/references/03_services.md:16), [MSA profile:42](C:/Sinera/SINERA-DOC/Skill/caem-atomizer/references/09_msa_sow.md:42), [CAEM skill:260](C:/Sinera/SINERA-DOC/Skill/caem-atomizer/SKILL.md:260), [DelegationManager:467](C:/Sinera/ATP/src/delegation/DelegationManager.sol:467).

## 2. Standing intent → quyền thực thi cụ thể

### 2.1 Ai cấp quyền, ai gọi, ai trả tiền

`DelegationManager.createSession(terms)` yêu cầu **`msg.sender == terms.root`**. Tài liệu standing intent, prompt, chữ ký ngoài một luồng tích hợp, hay việc backend giữ thông tin user approval không tự trở thành session. API này không có đường nhập signed delegation qua relayer; root phải thực hiện call on-chain, trực tiếp hoặc qua chính smart wallet của root. Root có nhiều session độc lập; ID gắn chain, manager, toàn bộ terms, root epoch và nonce. [DelegationManager:133](C:/Sinera/ATP/src/delegation/DelegationManager.sol:133), [DelegationManager:156](C:/Sinera/ATP/src/delegation/DelegationManager.sol:156), [DelegationManager:167](C:/Sinera/ATP/src/delegation/DelegationManager.sol:167).

Có hai đường mua hiện có:

| Đường thực thi | Buyer root / actor / payer | Vốn và allowance | Hệ quả backend |
|---|---|---|---|
| Delegate gọi Core trực tiếp | `rootBuyer=user`, actor=`terms.delegate`, payer=actor | Delegate phải có token và approve **EscrowVault** | Có thể dùng delegate EOA hoặc contract phù hợp. Nếu dùng EOA chung, tài sản nằm ở EOA đó; session không tạo chức năng root thu hồi token của EOA. |
| SessionExecutor theo user/session | `rootBuyer=user`, delegate=payer=executor; operator chỉ kích hoạt | Token đã nằm trong executor; executor approve Vault đúng gross cho từng call rồi reset allowance=0 | Phù hợp tách vốn theo session. Operator trả gas giao dịch; không có auto-pull token từ root. Root có thể `sweepToRoot()` vốn chưa escrow. |

Validator yêu cầu `payer == actor` ở cả direct và delegated; Vault thực sự `transferFrom(payer, vault, amount)` và kiểm tra đúng lượng debit/credit. Việc root approve Vault không giúp backend EOA gọi với `payer=root`, vì actor khi ấy là backend và sẽ bị từ chối. Session không phải ERC20 allowance; ERC20 allowance cũng không thay thế session hoặc buyer signature. [IntentValidator:223](C:/Sinera/ATP/src/core/IntentValidator.sol:223), [EscrowVault:127](C:/Sinera/ATP/src/settlement/EscrowVault.sol:127), [SessionExecutor:130](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:130), [SessionExecutor:145](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:145), [SessionExecutor:168](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:168).

### 2.2 Bootstrap executor bằng API đã có

1. Chọn root, operator, token và `userSalt`; gọi `predictExecutor` để biết địa chỉ delegate trước.
2. Root tạo session với `terms.delegate=predictedExecutor` và các giới hạn đã duyệt; lấy **session ID từ receipt/event** hoặc tính theo nonce/epoch đã xác nhận.
3. Root gọi `createExecutor(sessionId, operator, token, userSalt)`; factory yêu cầu session đang active, đúng root, đúng predicted delegate, đúng token.
4. Nạp working capital vào executor; không phải approve executor là đủ. Chọn số vốn phù hợp budget được cấp.
5. Khi đến lượt mua, operator gọi `executeCreate(encodedCoreCall, grossValue)`; executor chỉ cho selector `createAndEscrowWithSession`, session ID/token/root/payer/refund đúng binding.

Đây là các thao tác setup tách biệt trong ATP hiện có. Wallet có thể cung cấp trải nghiệm batch nếu wallet hỗ trợ, nhưng không được giả định factory tự tạo session hoặc tự lấy tiền. Executor chỉ initialize một lần, không có setter đổi operator/token/session. Khi thay binding cần session/executor mới; dùng `userSalt` mới nếu địa chỉ clone cũ đã deploy vì salt clone không chứa session ID. [SessionExecutorFactory:47](C:/Sinera/ATP/src/delegation/SessionExecutorFactory.sol:47), [SessionExecutorFactory:59](C:/Sinera/ATP/src/delegation/SessionExecutorFactory.sol:59), [SessionExecutorFactory:72](C:/Sinera/ATP/src/delegation/SessionExecutorFactory.sol:72), [SessionExecutor:75](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:75), [SessionExecutor:99](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:99).

### 2.3 Action mask và các quyền không đi kèm

| Bit / giá trị | Hành động được cấp | Điều kiện thực tế |
|---|---|---|
| `BUY_CREATE_AND_ESCROW` / 1 | Tạo và escrow Atom cho buyer root | Có thể dùng executor; mỗi create tiêu `grossValue` budget. |
| `SELL_ACCEPT_ORIGINAL` / 2 | Accept Atom đang pending cho seller root | Seller cấp session riêng; actor phải là delegate của seller session. |
| `SELL_PROPOSE_REVISION` / 4 | Seller đề nghị revision | Chỉ mode và execution/challenge duration, không sửa giá, quantity hay đối tác. |
| `BUY_REACCEPT_TERMS` / 8 | Buyer accept revision pending | Chỉ có tác dụng cho Atom/state/time tương ứng. |
| `BUY_CONFIRM_COMPLETION` / 16 | Buyer delegate release ACTIVE Atom | Atom phải dùng `ROOT_OR_DELEGATE`; không đợi executionDeadline. |

Không tự thêm accept, complete hoặc reaccept vào grant chỉ vì được cấp create. Không có action bit cho cancel, mở dispute, ký consensus, award, đổi inventory hoặc sweep. `SessionExecutor` chỉ forward **create**: cấp bit accept/complete cho địa chỉ executor không làm nó có entrypoint để sử dụng những bit đó; cần actor riêng hoặc adapter bổ sung đã được đánh giá. Backend EOA là operator cũng không được dùng session của executor để gọi trực tiếp vì exact delegate mismatch. [ATPConstants:13](C:/Sinera/ATP/src/libraries/ATPConstants.sol:13), [AtomCore:258](C:/Sinera/ATP/src/core/AtomCore.sol:258), [AtomCore:285](C:/Sinera/ATP/src/core/AtomCore.sol:285), [AtomCore:311](C:/Sinera/ATP/src/core/AtomCore.sol:311), [AtomCore:366](C:/Sinera/ATP/src/core/AtomCore.sol:366), [DelegationManager:235](C:/Sinera/ATP/src/delegation/DelegationManager.sol:235), [SessionExecutor:113](C:/Sinera/ATP/src/delegation/SessionExecutor.sol:113).

`ONE_SHOT` tiêu ở **bất cứ action thành công nào**, kể cả seller propose/accept không tiêu tiền; không dùng nó cho cả create và complete liên tiếp. Non-create vẫn kiểm tra gross ở `maxPerAtom`, price và quantity bounds nhưng `spendValue=0`; do đó seller acceptance không bị giới hạn tổng số đơn hoặc tổng doanh thu bằng spending budget. [DelegationManager:314](C:/Sinera/ATP/src/delegation/DelegationManager.sol:314), [DelegationManager:349](C:/Sinera/ATP/src/delegation/DelegationManager.sol:349), [AtomCore:753](C:/Sinera/ATP/src/core/AtomCore.sol:753).

### 2.4 Scope cố định và renewal qua nhiều kỳ

Config và settlement token luôn exact. `profileScope`, `counterpartyScope`, `objectScope`, `assetScope`, `commercialPolicyScope`, `assetPolicyScope` là exact khi khác zero; zero là wildcard cho trường đó. `resolutionPolicyScope` bắt buộc khác zero cho create/accept/propose/reaccept, nên auto-create luôn dùng resolution policy đã bind. Completion mode là bit mask; bốn TimePolicy duration có min/max. Acceptance/reacceptance duration bằng zero bỏ qua range check; min terms của hai field vẫn phải >0. Execution có thể min=0; challenge min phải >0. [DelegationManager:237](C:/Sinera/ATP/src/delegation/DelegationManager.sol:237), [DelegationManager:276](C:/Sinera/ATP/src/delegation/DelegationManager.sol:276), [DelegationManager:419](C:/Sinera/ATP/src/delegation/DelegationManager.sol:419).

**Failure mode quan trọng của compiler:** nếu kỳ 1 bind `objectScope=hash(product, period1)` nhưng kỳ 2 phát `objectRef=hash(product, period2)`, grant cũ reject kỳ 2. Tương tự với commercial hash chứa cả ngày kỳ, hoặc assetId/assetPolicyHash mới cho từng kỳ. Đây là lựa chọn mapping của backend, không phải subscription mặc nhiên không được hỗ trợ.

| Cách mapping | Hỗ trợ trong runtime hiện có | Điều backend phải nói rõ / kiểm tra |
|---|---|---|
| Stable product `objectRef` + stable approved policy template hash; period facts gắn vào từng Atom trong app | Exact scopes dùng lại được; mỗi kỳ có salt/Atom ID riêng | Chu kỳ, kỳ đã trả và nội dung cụ thể là ledger/policy app. Hash template không khiến runtime đọc lịch hay kiểm uniqueness theo tháng. |
| Mỗi kỳ có object/hash/asset riêng | Dùng grant mới exact từng kỳ, hoặc session có wildcard cho field cần thay đổi và giới hạn khác | Grant mới cần root cấp. Wildcard là quyền rộng hơn, không được mô tả thành exact scope. |
| Capacity theo tháng ở app, stable on-chain object, `quantity=0` | Hỗ trợ payment-only Atom | App quản lý capacity/entitlement calendar; không tuyên bố AssetRegistry đang reserve capacity đó. |
| Stable asset inventory on-chain | Exact assetScope/assetPolicyScope dùng lại được | Inventory tiêu dần theo disposition; không tự reset theo tháng. |
| Asset mới mỗi tháng | Exact scope asset cũ không dùng được | Cần grant mới hoặc assetScope **và** assetPolicyScope cho phép thay đổi; nếu wildcard asset, vẫn phải cấu hình buyer `maxUnitPrice>0` cho q>0. |

AtomCore reserve theo assetId và seller, không tự so sánh Atom.objectRef với objectRef từng dùng để tạo assetId. Compiler/backend phải xác nhận liên kết catalog → seller → object → asset, đặc biệt khi dùng wildcard. [AtomCore:928](C:/Sinera/ATP/src/core/AtomCore.sol:928), [AssetRegistry:119](C:/Sinera/ATP/src/asset/AssetRegistry.sol:119), [AssetRegistry:166](C:/Sinera/ATP/src/asset/AssetRegistry.sol:166).

Session terms **không có scope trực tiếp** cho acceptanceMode, intentSalt, intentDeadline, thời điểm not-before, kỳ thương mại, số lần gọi hay expectedFeePolicyHash. `commercialPolicyScope` chỉ equality hash, không giải mã rule. Giá buyer chỉ có trần gross/unit: `minGrossValue` được thực thi cho seller action, không phải buyer action; `maxQuantity=0` nghĩa là không có trần quantity session, không phải bắt buộc q=0. Nếu muốn create chỉ q=0 có thể bind exact asset policy `{assetId:0, disposition:NONE}` vì validator loại mọi q>0 với policy đó. [ATPTypes:166](C:/Sinera/ATP/src/types/ATPTypes.sol:166), [DelegationManager:323](C:/Sinera/ATP/src/delegation/DelegationManager.sol:323), [DelegationManager:488](C:/Sinera/ATP/src/delegation/DelegationManager.sol:488), [IntentValidator:262](C:/Sinera/ATP/src/core/IntentValidator.sol:262).

## 3. Tháng lịch, budget, expiry và hủy đăng ký

Runtime tính `periodIndex=floor((block.timestamp-session.createdAt)/periodSeconds)`. Đây là các bucket giây độ dài cố định từ block tạo session; không phải tháng 28/29/30/31 ngày, không phải ngày mùng một, không rolling window. Boundary cho phép hai lần chi ở hai phía sát nhau của hai bucket. Không có `validFrom`, delay giữa lần mua hay “một charge mỗi tháng” trong terms. Scheduler và bảng kỳ thương mại phải ngăn early/duplicate charge. [DelegationManager:149](C:/Sinera/ATP/src/delegation/DelegationManager.sol:149), [DelegationManager:328](C:/Sinera/ATP/src/delegation/DelegationManager.sol:328), [ATPTypes:166](C:/Sinera/ATP/src/types/ATPTypes.sol:166).

Hệ quả thiết kế: không đặt `periodSeconds=30 days` rồi tuyên bố đã enforce calendar-month exact. Với subscription theo tháng lịch, chọn budget guard phù hợp và ghi rõ có thể lệch bucket; scheduler dùng ngày/tháng/timezone đã duyệt. Nếu yêu cầu chống sai lịch ngay cả khi operator làm sai, cần adapter/lớp quyền có kiểm tra lịch hoặc grant theo kỳ, vượt phạm vi guarantee của session hiện tại. Một session nhiều kỳ với budget không có nghĩa phải ký lại từng tháng; ký lại chỉ cần khi mapping/authorization đòi scope mới hoặc session hết hạn/bị revoke.

| Trường/trạng thái | Chính xác trong runtime | Việc backend cần thực hiện |
|---|---|---|
| `maxPerAtom` | Gross risk mỗi action; zero không phải unlimited cho create vì gross>0 | Lưu token base units, price ceiling và gross đã duyệt. |
| `maxPerPeriod` + `periodSeconds` | Cả hai cùng zero (tắt) hoặc cùng khác zero; chỉ create tăng tiền đã chi | Theo dõi cả thương mại calendar lẫn on-chain bucket; không dùng counter này làm số đơn bán. |
| `lifetimeCap` | Zero = không đặt lifetime cap; cap khác zero không reset qua kỳ | Root có nhiều session, budget không cộng gộp toàn root; tránh vô tình cấp nhiều grant chồng nhau. |
| `maxQuantity` | Trần mỗi action, không phải quota tổng quantity/kỳ | Nếu cần 1 unit/tháng, ledger app và mapping phải kiểm tra. |
| Refund/cancel/expiry của Atom | Không khôi phục budget đã tiêu ở create | Replenish/retry sau refund phải nằm trong quota còn lại hoặc grant mới; refund cũng về root, không refill executor. |
| Giao dịch create revert | Toàn bộ writes/budget/escrow trong transaction rollback | Retry lỗi kỹ thuật không tự tiêu budget, nhưng trước retry phải phân biệt receipt mất với tx đã thành công. |
| `UNTIL_TIMESTAMP` | Phải lớn hơn now lúc cấp; không active khi `now>=validUntil` | Không scheduler job mới ở expiry; không mặc định có grace period. |
| `NO_EXPIRY` | validUntil=0; yêu cầu maxPerAtom/maxPerPeriod/periodSeconds>0, profileScope khác zero và ít nhất counterparty/object/asset scope khác zero | Có thể renewal lâu dài nếu còn vốn/budget/quyền; không có cron nằm trong hợp đồng. |
| `revokeSession` / `revokeAll` | Root revoke một session hoặc tăng epoch để vô hiệu các session cũ | Hủy subscription phải đồng bộ lịch app và quyền; không đảo Atom đã tạo, không tự sweep vốn chưa dùng. |

Nguồn cho bảng: [DelegationManager:320](C:/Sinera/ATP/src/delegation/DelegationManager.sol:320), [DelegationManager:328](C:/Sinera/ATP/src/delegation/DelegationManager.sol:328), [DelegationManager:340](C:/Sinera/ATP/src/delegation/DelegationManager.sol:340), [DelegationManager:349](C:/Sinera/ATP/src/delegation/DelegationManager.sol:349), [DelegationManager:427](C:/Sinera/ATP/src/delegation/DelegationManager.sol:427), [DelegationManager:459](C:/Sinera/ATP/src/delegation/DelegationManager.sol:459), [DelegationManager:523](C:/Sinera/ATP/src/delegation/DelegationManager.sol:523), [DelegationManager:205](C:/Sinera/ATP/src/delegation/DelegationManager.sol:205).

Session binding config luôn exact, trong khi create chỉ chấp nhận activeConfigId hiện tại. Khi governance chuyển config, session cũ không tự migrate để tạo mới; backend cần phát hiện, compile policy/fee theo config mới và xin grant mới thích hợp. Các Atom cũ dùng config snapshot của chúng. [AtomCore:602](C:/Sinera/ATP/src/core/AtomCore.sol:602), [AtomCore:753](C:/Sinera/ATP/src/core/AtomCore.sol:753), [DelegationManager:237](C:/Sinera/ATP/src/delegation/DelegationManager.sol:237).

## 4. Listing 1.000 đơn vị × giá 10; user mua 1

Đây là **một purchase Atom cho lượng mua 1**, không phải Atom mua toàn bộ 1.000 và cũng không cần tạo 1.000 Atom lúc publish catalog. Hai representation hợp lệ tùy sản phẩm muốn đăng ký inventory hay chỉ thanh toán dịch vụ:

### A. Inventory ATP được đăng ký

Seller gọi `createAsset(productObjectRef, 1000, 1, 1)` hoặc issuer đã được cấp role gọi `createAssetFor(seller, ...)`; assetId namespaced theo chain/registry/seller/object. Giá không nằm trong AssetRegistry. Backend listing lưu giá và terms; mỗi purchase compile `quantity=1`, `assetId` đó, disposition đã duyệt, `grossValue=10*10^d` nếu giá 10 đơn vị settlement token và token có d decimals. ATP dùng số nguyên base units, không tự biết USD, FX hay peg. Tránh hardcode decimals từ ký hiệu token. [AssetRegistry:107](C:/Sinera/ATP/src/asset/AssetRegistry.sol:107), [AssetRegistry:119](C:/Sinera/ATP/src/asset/AssetRegistry.sol:119), [AssetRegistry:124](C:/Sinera/ATP/src/asset/AssetRegistry.sol:124), [ATPTypes:109](C:/Sinera/ATP/src/types/ATPTypes.sol:109).

Partial purchase `q=1` trong inventory 1000 được hỗ trợ trực tiếp: reserve giảm available 1, tăng locked 1. Không yêu cầu q bằng initial supply. Nếu muốn bán lô tối thiểu 10, dùng min/step thích hợp; q=1 lúc đó đúng là bị từ chối. Đơn vị chia nhỏ phải chọn scale nguyên ở mức catalog/asset; không có float, và min/step immutable sau create. `AssetRegistry` không enforce giá, tổng giá trị listing hay một hard maximum supply: seller/issuer có thể increase inventory. [AssetRegistry:151](C:/Sinera/ATP/src/asset/AssetRegistry.sol:151), [AssetRegistry:299](C:/Sinera/ATP/src/asset/AssetRegistry.sol:299), [AssetRegistry:329](C:/Sinera/ATP/src/asset/AssetRegistry.sol:329), [AssetRegistry:343](C:/Sinera/ATP/src/asset/AssetRegistry.sol:343).

Buyer session có thể dùng `maxPerAtom=10*10^d`, `maxQuantity=1`, `maxUnitPrice=10*10^d`, exact product/seller/asset policy. Đây là các **trần**, không tự bắt buộc buyer mua đúng giá 10. Seller auto-accept session có `minGrossValue=10*10^d` và `minUnitPrice=10*10^d`, kèm maxPerAtom thích hợp, để không accept đơn rẻ hơn. Với q=1 và cả hai phía ràng buộc này, create+seller accept giữ được giá 10. Nếu dùng seller pre-sign, exact intent signature giữ gross/quantity chính xác. [DelegationManager:448](C:/Sinera/ATP/src/delegation/DelegationManager.sol:448), [DelegationManager:488](C:/Sinera/ATP/src/delegation/DelegationManager.sol:488), [ATPHashing:164](C:/Sinera/ATP/src/libraries/ATPHashing.sol:164).

`SELLER` acceptance escrow tiền ngay lúc create nhưng reserve inventory **chỉ khi accept/reaccept**. Nhiều pending orders có thể cùng nhắm lượng còn lại; accept sau có thể fail vì hết inventory, trong khi tiền của pending Atom vẫn đang escrow. Backend cần reservation/queue app hoặc cơ chế xử lý hết hàng; không được báo “đã giữ hàng on-chain” ngay khi pending create. Với `NONE` và seller consent hợp lệ, reserve ngay lúc create và thiếu hàng làm toàn transaction revert. [AtomCore:645](C:/Sinera/ATP/src/core/AtomCore.sol:645), [AtomCore:655](C:/Sinera/ATP/src/core/AtomCore.sol:655), [AtomCore:248](C:/Sinera/ATP/src/core/AtomCore.sol:248), [AssetRegistry:169](C:/Sinera/ATP/src/asset/AssetRegistry.sol:169).

Disposition quyết định accounting khi release: `ENTITLE_BUYER` tăng entitlement rootBuyer; `CONSUME_BUYER` tăng consumed; `UNLOCK_SELLER` trả available; `BURN` tăng burned. Không có entitlement expiry theo tháng, mint quota tự động hay external redemption trong module. Subscription capacity mỗi tháng cần app reset/period ledger, explicit inventory increase, hoặc asset theo kỳ với scope tương ứng. [ATPTypes:43](C:/Sinera/ATP/src/types/ATPTypes.sol:43), [AssetRegistry:229](C:/Sinera/ATP/src/asset/AssetRegistry.sol:229), [AssetRegistry:137](C:/Sinera/ATP/src/asset/AssetRegistry.sol:137).

### B. Product/service template ngoài chain

Catalog vẫn có thể ghi 1000 units available, giá 10, mua 1; app kiểm tồn kho, pricing, quyền sử dụng và fulfillment. Nếu **không có registered AssetRegistry inventory** thì Atom thanh toán có `quantity=0`, `assetId=0`, disposition `NONE`; purchasedUnits=1 nằm trong commercial data. Điều này không có nghĩa user mua zero dịch vụ. Nó chỉ tách commercial units khỏi quantity được runtime reserve/settle. [IntentValidator:262](C:/Sinera/ATP/src/core/IntentValidator.sol:262), [AtomCore:928](C:/Sinera/ATP/src/core/AtomCore.sol:928), [CAEM runtime binding](C:/Sinera/SINERA-DOC/caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md).

Giá 10 phải ghi rõ gross người mua trả hay net người bán nhận. Ordinary stablecoin release trừ fee theo snapshot (hiện policy 250 bps), nên gross 10 cho seller 9,75 token nếu chia hết base units; muốn seller net 10 cần tính gross-up số nguyên và kiểm lại buyer budget. Dispute route khác: fee 5% hoặc 15% trên toàn gross escrow, không áp dụng thêm ordinary fee. [SettlementFeePolicy:18](C:/Sinera/ATP/src/settlement/SettlementFeePolicy.sol:18), [SettlementEngine:135](C:/Sinera/ATP/src/settlement/SettlementEngine.sol:135).

## 5. Seller listing, presign và auto-accept

Một catalog listing không tự là sự đồng ý rootSeller mà Core hiểu. Có hai đường consent hiện hữu, đều dùng được cho subscription/mua lẻ:

| Đường | Mức tự động hóa khả dụng | Backend phải chuẩn bị |
|---|---|---|
| `acceptanceMode=SELLER` | Buyer create bằng grant có trước; seller root hoặc seller delegate accept từng Atom. Seller có thể cấp trước session `SELL_ACCEPT_ORIGINAL` và agent theo dõi event để accept nếu terms phù hợp. | Seller session riêng, actor thực thi, pending queue/deadline, inventory preflight; không cần seller ký lại bằng tay mỗi đơn nếu grant đã đủ. |
| `acceptanceMode=NONE` | Create đi thẳng ACTIVE nếu seller consent hợp lệ cho exact AtomIntent. | Seller EOA signature hoặc ERC1271 root validation cho digest; signature bao gồm buyer/payer/refund, quantity/gross, policy hashes, fee hash/config, deadline/salt. Có thể chuẩn bị trước các intent cụ thể, không có generic partially-filled listing signature của EOA trong Core. |

Seller delegation **không thay thế chữ ký rootSeller ở đường NONE**. Runtime `_validateSellerConsent` không tra seller session. Smart-contract seller root có thể triển khai ERC1271 policy riêng, nhưng đó là thành phần ứng dụng/contract bổ sung, không được giả định chỉ listing database là đủ; khi EITHER_ROOT còn cần root eligibility proof phù hợp. [IntentValidator:378](C:/Sinera/ATP/src/core/IntentValidator.sol:378), [IntentValidator:328](C:/Sinera/ATP/src/core/IntentValidator.sol:328), [AtomCore:258](C:/Sinera/ATP/src/core/AtomCore.sol:258), [ATPHashing:164](C:/Sinera/ATP/src/libraries/ATPHashing.sol:164).

Với template 1000 units, listing nhiều lần mua nên mỗi lần có intent/salt mới cho q đã chọn. Không tái dùng một presigned intent gross=10000/q=1000 rồi thay q=1; thay trường đã hash làm chữ ký không hợp lệ. Partial fill của **inventory listing qua nhiều intent** được hỗ trợ; partial mutation của **một signed intent/Atom đã tạo** không phải API hiện có. [ATPHashing:164](C:/Sinera/ATP/src/libraries/ATPHashing.sol:164), [IntentValidator:389](C:/Sinera/ATP/src/core/IntentValidator.sol:389), [AtomCore:195](C:/Sinera/ATP/src/core/AtomCore.sol:195).

## 6. Nhiều counterparties và hai điều khoản trả tiền trong hợp đồng ba ngày

Mỗi Atom chỉ có một rootBuyer, một rootSeller, một settlement token, một gross và một terminal settlement. Agent có thể lập hai Atom độc lập cho hai khoản tiền, hoặc nhiều Atom theo nhà cung cấp. Mỗi Atom giữ riêng counterparties, object/period, timing, amount, evidence và trạng thái; parent contract/plan/dependency graph nằm trong backend. Các Atom không cần cùng thời điểm activate hay cùng kết quả. [ATPTypes:109](C:/Sinera/ATP/src/types/ATPTypes.sol:109), [AtomCore:619](C:/Sinera/ATP/src/core/AtomCore.sol:619), [SettlementEngine:109](C:/Sinera/ATP/src/settlement/SettlementEngine.sol:109).

Ví dụ thiết kế cho hợp đồng 3 ngày có khoản A và B: giữ plan 3 ngày trong app; đến trigger khoản A thì tạo Atom A với gross/counterparty đã xác định, đến trigger khoản B thì tạo Atom B. Nếu B phụ thuộc acceptance A, scheduler kiểm bằng trạng thái/evidence/decision được chỉ định trước khi tạo B. Nếu hai khoản độc lập thì không tự thêm dependency. Nếu muốn escrow cả hai từ đầu, tạo hai Atom ngay và thừa nhận từng clock sẽ tính từ activation riêng. Đây là lựa chọn business workflow, không phải Core tự hiểu hợp đồng 3 ngày.

Một buyer có thể cấp các session exact counterparty riêng cho từng seller; hoặc một session `counterpartyScope=0` cho nhiều seller dưới các bound còn lại. Trường scope này không chứa danh sách whitelist: multi-seller allowlist ở app, hay tách grant cho từng seller nếu cần enforcement on-chain. Các session tách có budget tách; một session wildcard có shared spending budget nhưng quyền chọn seller rộng hơn. Một token/config khác cần session tương ứng. [DelegationManager:237](C:/Sinera/ATP/src/delegation/DelegationManager.sol:237), [DelegationManager:246](C:/Sinera/ATP/src/delegation/DelegationManager.sol:246), [DelegationManager:328](C:/Sinera/ATP/src/delegation/DelegationManager.sol:328), [DelegationManager:133](C:/Sinera/ATP/src/delegation/DelegationManager.sol:133).

Mapping tiền cố định theo vai trò: `rootBuyer` là principal bên chi; payer là caller/delegate/executor có vốn; ordinary RELEASE trả rootSeller; REFUND trả rootBuyer; entitlement/consumption cũng gắn rootBuyer. Delegate/operator, người nhận dịch vụ thực tế hoặc inspector không tự trở thành người nhận tiền. Muốn trả hai providers dùng hai Atom. Muốn provider trả credit/recovery sau finality thì tạo payable ngược hướng với provider là rootBuyer và khách là rootSeller, cùng authority/funding của bên chi mới. Không dùng REFUND của một Atom ngược chiều để mô tả khoản phải trả cho khách. [IntentValidator:229](C:/Sinera/ATP/src/core/IntentValidator.sol:229), [SettlementEngine:164](C:/Sinera/ATP/src/settlement/SettlementEngine.sol:164), [SettlementEngine:178](C:/Sinera/ATP/src/settlement/SettlementEngine.sol:178).

Không có `netReceiver` tùy ý độc lập với rootSeller hay redirect refund tùy ý. Bản ghi app có thể tách người dùng dịch vụ/địa chỉ giao hàng với principal thanh toán; nếu yêu cầu quyền tài sản on-chain hoặc money payout tới bên thứ ba, phải chọn root mapping được duyệt hoặc settlement adapter khác, không chỉ thêm metadata.

## 7. TimePolicy của mỗi Atom không phải lịch hợp đồng cha

Create escrow ngay toàn gross. Khi SELLER, pending deadline = creation+a; accept thực tế mới đặt execution deadline E=activation+e và challenge C=E+c. NONE active ngay tại create. Reaccept reset E/C từ lúc reaccept. `e=3 days` do đó nghĩa là 3 ngày kể từ activation, không mặc định ngày kết thúc hợp đồng cha hay ngày trả tiền cố định. [AtomCore:645](C:/Sinera/ATP/src/core/AtomCore.sol:645), [AtomCore:658](C:/Sinera/ATP/src/core/AtomCore.sol:658), [AtomCore:714](C:/Sinera/ATP/src/core/AtomCore.sol:714), [AtomCore:736](C:/Sinera/ATP/src/core/AtomCore.sol:736).

ROOT_ONLY/ROOT_OR_DELEGATE cho buyer có quyền confirm ngay sau ACTIVE trước C, không bắt buộc chờ E hoặc chứng chỉ. TIMEOUT_ONLY loại early confirmation, nhưng mọi mode ACTIVE đều RELEASE khi ai đó gọi timeout tại t>=C; `c>0` bắt buộc. Transaction không tự chạy khi đồng hồ tới hạn: cần keeper/operator/root bất kỳ trigger. Backend phải chọn timing phù hợp và hiển thị đúng quyền; không biểu diễn “chỉ trả khi certificate hợp lệ” bằng ROOT_ONLY đơn thuần. [IntentValidator:255](C:/Sinera/ATP/src/core/IntentValidator.sol:255), [AtomCore:349](C:/Sinera/ATP/src/core/AtomCore.sol:349), [AtomCore:366](C:/Sinera/ATP/src/core/AtomCore.sol:366), [AtomCore:456](C:/Sinera/ATP/src/core/AtomCore.sol:456).

## 8. Salt, nonce và idempotency của scheduler

Atom ID là `keccak256(abi.encode(ATOM_ID_V1, chainId, AtomCore, rootBuyer, intentSalt))`. Nó **không** chứa seller, config, session ID, gross hay full intent hash. `consumedIntent[atomId]` chặn create lần hai kể cả đã finalized. Vì vậy backend phải dùng namespace salt chung theo buyer/Core, không reset salt=1 cho mỗi session hoặc seller. Cùng salt nhưng sửa giá cũng không tạo được Atom thứ hai; đổi salt tùy tiện khi retry lại có thể tạo mua trùng. [IntentValidator:389](C:/Sinera/ATP/src/core/IntentValidator.sol:389), [AtomCore:195](C:/Sinera/ATP/src/core/AtomCore.sol:195), [AtomCore:222](C:/Sinera/ATP/src/core/AtomCore.sol:222), [AtomCore:628](C:/Sinera/ATP/src/core/AtomCore.sol:628).

Thiết kế backend đề xuất, không phải algorithm bắt buộc của ATP:

- Tạo `materializationKey` ổn định từ standingIntentId/version, periodStart/periodEnd, paymentClauseId, counterparty, purchase sequence được duyệt; domain-separate và ABI/canonical-encode rõ ràng, băm thành uint256 salt. Không dùng thời gian retry hay random mỗi lần chạy job.
- Lưu unique key trong DB trước broadcast, kèm chain/Core/root/config/session, payload hash, salt, predicted Atom ID và transaction attempts. Business uniqueness theo period/clause nằm ở DB; runtime chỉ enforce uniqueness salt.
- Trước retry kiểm `consumedIntent`, trạng thái Atom, receipt và logs theo confirmation policy. “RPC timeout” không phải bằng chứng create thất bại. Xử lý reorg và reconcile event với ledger thay vì chỉ dựa status job.
- Nếu intent chưa consumed và đã expired, refresh deadline/fee chỉ trong authority còn hiệu lực; signature NONE cũ có thể phải xin lại vì digest đổi. Nếu đã consumed, replacement phải có quyết định rõ cho Atom cũ và identity mới, không coi là network retry.
- Quản lý riêng ba loại số: root `nextSessionNonce` dùng tạo session; Ethereum transaction nonce của sender/operator; `intentSalt` dùng Atom identity. Session ID còn bind root epoch; root tạo session khác song song có thể làm dự đoán nonce cũ không còn đúng. Ưu tiên session ID từ event đã xác nhận.

Runtime chống duplicate exact Atom, không có subscription registry hay `periodPaid` map để biết hai salts khác nhau cùng là phí tháng 11. Quan sát trạng thái và idempotency ở app là phần triển khai bắt buộc của automation, không phải một giả định về sự trung thực của chữ ký. [DelegationManager:100](C:/Sinera/ATP/src/delegation/DelegationManager.sol:100), [DelegationManager:140](C:/Sinera/ATP/src/delegation/DelegationManager.sol:140), [SessionExecutorFactory:47](C:/Sinera/ATP/src/delegation/SessionExecutorFactory.sol:47), [AtomCore:628](C:/Sinera/ATP/src/core/AtomCore.sol:628).

## 9. Ranh giới readiness có thể dùng cho báo cáo backend

| Khả năng sản phẩm | Kết luận runtime | Phần backend/execution service phải có |
|---|---|---|
| Publish template 1000 units/giá 10, mua 1 | Supported qua catalog + exact purchase; optional AssetRegistry | Catalog/version/price/unit mapping, availability và consent path; không bắt buộc toàn supply thành một Atom. |
| Agent mua lại hàng tháng sau user grant | Supported với session hợp lệ, vốn và consent seller | Calendar scheduler, per-period identity, budget/funding monitor, cancellation, tx sender/reconciliation. |
| Không hỏi user ký buyer mỗi kỳ | Supported qua root-created grant còn hiệu lực | Upfront root setup; không nhầm việc planner lưu approved flag với active grant. |
| Tự debit ERC20 từ root EOA bằng session | Không phải chức năng current executor | Prefund executor hiện có, hoặc funding/smart-wallet adapter được duyệt riêng. |
| Seller auto-accept orders | Supported qua seller session và delegate actor | Event watcher, policy validation, inventory và deadline handling; buyer executor không forward accept. |
| Một EOA presign listing rồi bất kỳ buyer sửa amount/quantity để fill | Không phải signature model hiện tại | Exact presigned intents hoặc SELLER auto-accept; custom ERC1271 policy là mở rộng riêng. |
| Milestone/hai clause/nhiều counterparties → nhiều Atom | Supported | Graph/plan ledger, action-specific authority, independent monitoring và materialization. |
| Dependency/calendar/certificate enforce cứng trong Core | Không có semantics đó | App gate đủ nếu sản phẩm chỉ hứa app orchestration; nếu cần chain enforcement phải adapter/design thêm. |
| Root-only refund, seller payout, registered inventory | Enforced như mô tả | Không cho UI tự redirect receiver; tách physical/service beneficiary khỏi protocol recipient. |
| Một Atom thanh toán nhiều lần/multi-recipient sellers | Không có trong shape hiện tại | Tách Atoms đúng quyền/tiền, như user đã làm rõ; không coi đây là blocker cho plan nhiều Atom. |
| Kỳ mới đổi config/token/exact scopes | Có thể tiếp tục bằng grant thích hợp | Version/authorization refresh có chủ đích, không silently broaden grant. |

Từ review runtime này có thể nói **đường xây backend là khả thi trên ATP hiện tại cho ba ví dụ đã nêu**. Chưa thể nói backend cụ thể đã triển khai hoặc đã chạy đầy đủ luồng recurring chỉ từ hợp đồng và tài liệu; cần bằng chứng thực thi của chính app: grant setup, scheduler, catalog/ledger, signature/transaction service, persisted idempotency và recovery. Đây là danh sách thành phần kỹ thuật cần đối chiếu, không phải phán đoán nguồn nghiệp vụ thiếu.

## 10. Deployment và mức bằng chứng

Binding hiện có: chain 97, Core `0x5db8ce9604c03cc43a5dc9dc20fb76583ba5a46c`, config `0x7abc539244cf4517dc09c0ea4bb3458eddecf79a2c37249e740da03f3d5b36bd`; DelegationManager `0x1624463de4727d91d027fcc16c6b3d932cbd38d5`, SessionExecutorFactory `0x1721b784acdd2f1f691ec032dca3b86a030b2294`, AssetRegistry `0x321176242797a9a07b5c317bdbba647d3e3be514`. Manifest có executor implementation; mỗi user/session cần clone setup riêng. [deployment manifest:3](C:/Sinera/ATP/deployments/bsc-testnet-20261008/deployment-manifest.json:3).

Bằng chứng đã có trước review này: [deployment v3](C:/Sinera/ATP/deployments/bsc-testnet-20261008/active-deployment-verification-v3.json), [local validation summary](C:/Sinera/ATP/deployments/bsc-testnet-20261008/local-validation/summary.json), [current read-only probe results](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/testnet-readonly-results.json). Probe synthetic creation không chứng minh scheduler subscription hoặc entire app flow. Các test source liên quan trực tiếp gồm [DelegationManager boundaries/budgets](C:/Sinera/ATP/test/delegation/DelegationManager.t.sol:543), [executor funding/allowance](C:/Sinera/ATP/test/delegation/SessionExecutor.t.sol:189), [seller delegation/inventory](C:/Sinera/ATP/test/core/AtomCoreSellerDelegation.t.sol:135), [executor không forward seller action](C:/Sinera/ATP/test/core/AtomCoreSellerDelegation.t.sol:698). Không chạy thêm test hoặc transaction trong review này.

Operational separation của authority wallets testnet vẫn `NOT_ACHIEVED` theo binding/evidence trước: các ví approval/execution/case và committee member helpers dùng chung controller. Điều đó không loại khả năng recurring purchase, nhưng không được biến testnet deployment này thành bằng chứng arbitration vận hành độc lập hoặc production readiness. [runtime binding](C:/Sinera/SINERA-DOC/caem-commercial-shared/runtime/ATP_2_4_RUNTIME_BINDING.md), [runtime authority report](C:/Sinera/ATP/reports/caem-domain-modeling-20261008/runtime-authority-timepolicy.md).
