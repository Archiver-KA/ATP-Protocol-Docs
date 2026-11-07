# Tiến độ triển khai ATP và kế hoạch App riêng

Ngày: 28/09/2026. Baseline ATP: `48eb785a960ec0332e9c15f90b3960a1b66903c4`.
**Cập nhật mới nhất: full local regression đạt 367/367 kết quả trên 23 suites;
21 Python tests và kiểm tra định dạng đều đạt.**

## Phạm vi đã chốt

Người dùng cho bắt đầu theo kế hoạch, sau đó chỉ rõ: **code App chỉ lập kế hoạch, chưa sửa lúc này**.
Các file App mới tạo trong lượt triển khai đã được gỡ đúng phạm vi; không sửa/xóa file App có sẵn.
App giữ nguyên các thay đổi của người dùng từ trước. Không có migration, tạo ví, cấp quyền,
gửi giao dịch, bật billing, deploy hoặc unpause trong lượt này.

- ATP: thêm `test/core/AtomCoreSellerDelegation.t.sol`; cập nhật hướng dẫn chạy trong README.
- Không thay đổi `src/`, compiler/EVM config, contract ABI hoặc domain2.4.0.
- App: [kế hoạch triển khai riêng](SINERA_APP_AGENT7702_IMPLEMENTATION_PLAN_VI.md), chỉ tài liệu local.
- Các tài liệu được Git ignore; repo ATP vẫn chỉ nhận code/config/dependencies và root README.

## Bộ kiểm thử quyền Seller mới

27 test functions sử dụng Core, Validator, DelegationManager, AssetRegistry, Vault, settlement,
config và arbitration modules thực trong môi trường Foundry local. ERC20 fixture là mock;
caller là EOA qua cheatcode. Đây là kiểm thử semantics ATP, không phải transaction EIP-7702 thật.

| Nhóm assertion | Test đại diện |
|---|---|
| Seller không cần vốn/allowance; tiền bán về Root | `testAcceptReservesSellerInventoryAndPaysRootNotDelegate` |
| Bit accept/revision riêng; scope Root/delegate/token/policy/price/quantity/time | `testAcceptOnlySessionCannotPropose`, `testBothSellerActionsEnforceAllIdentityAndPolicyScopes` và các matrix tests |
| Session theo token, cùng Agent | `testSameAgentCanUseSeparateSellerSessionsForTwoTokens` |
| Spend counters không là sales cap | `testRepeatedSellerAcceptAndProposalDoNotConsumeSpendBudgets` |
| Expiry, revoke riêng/toàn bộ, ONE_SHOT | `testSellerSessionExpiryAtExactBoundaryForBothActions` và revoke/one-shot tests |
| Proposal chưa ACTIVE; Buyer reaccept; giữ economics | `testRevisionRequiresBuyerReacceptAndKeepsEconomicTerms` |
| Deadline chính xác và proposal inclusion trễ | Acceptance/reaccept T−1/T/T+1; `testDelegatedProposalCannotShortenWindowAndStaleDeadlineDoesNotConsumeOneShot` |
| Rollback nguyên tử và chống lặp | Inventory failure không tiêu ONE_SHOT; duplicate không reserve/activate lần hai |
| Không mở rộng quyền Root hoặc Buyer | Root-only actions/completion bị từ chối; executor không forward Seller selector; Agent không thay chữ ký Root khi NONE |
| Không cấp quyền inventory Root | Agent không tăng tồn kho asset của Seller; asset tự tạo thuộc Agent |

Review source độc lập không phát hiện lỗi đáng kể trong expectations/caller/scope/rollback.
Không tuyên bố suite này bao phủ toàn bộ TIME-01…26, các biên horizon/zero execution hoặc gasless.
158 case IDs trong test plan vẫn là ma trận rộng cho cả App/provider/DB/runtime, không phải158 tests đã pass.
Mapping tới yêu cầu: phần contract của SELL-01…11; AUTH-03/04/05/07/09 về session/binding;
một phần TIME-09/11/12/13/14/18/23/24. Không đánh dấu SELL-12, PAY/CAP/LED hoặc GAS đã đạt
chỉ từ suite này; phần App/provider của một ID vẫn cần evidence riêng.

## Kết quả lượt trước — Seller focused

| Lệnh | Kết quả |
|---|---|
| `forge build --skip test --skip script` | Exit0, compilation skipped từ cache; không phải bằng chứng clean build mới |
| `forge test --match-contract AtomCoreSellerDelegationTest -vv` | **27 passed,0 failed,0 skipped** sau sửa fixture clock |
| `forge test --summary` | Exit0 nhưng chỉ chạy suite mới27 tests; **không phải full regression** |
| `forge fmt --check test/core/AtomCoreSellerDelegation.t.sol` | Pass |
| `git diff --check` | Pass; chỉ có thông báo chuyển LF/CRLF của Git trên Windows |

Lượt focused đầu:24/27 pass;3 ca lỗi do fixture time-travel dùng `block.timestamp` qua
`vm.warp` trong cấu hình viaIR. Trace cho thấy expected deadline/terms bị tối ưu theo giả định
timestamp không đổi trong một transaction. Đã sửa toàn bộ11 clock reads của file mới sang
`vm.getBlockTimestamp()` và chạy lại đạt27/27, không sửa protocol hoặc giảm optimizer để vượt test.

Kiểm tra discovery: repo có23 file `.t.sol` nhưng `forge test --list` từ cache chỉ thấy suite mới.
Config không có match/no_match filter. Artifact cũ của `AtomCoreLifecycleTest` và
`DelegationManagerTest` có ABI tests nhưng bytecode rỗng; artifact suite mới có bytecode.
Vì vậy không dùng cached summary để chứng nhận regression toàn repo. Không xóa cache/artifact
có sẵn; đợt regression đầy đủ cần biên dịch artifacts thực thi đầy đủ ở output/cache riêng,
giữ nguyên profile compiler. Phần thay đổi hiện tại chỉ thêm test và README, không production source.
Attempt regression riêng ba suite đã được khởi chạy rồi hủy trước khi có kết quả; không tính pass.
Không còn tiến trình forge/solc của lượt này chạy nền khi bàn giao.

Baseline App đã chạy trước khi kết thúc nhánh code App: `npm test -- --reporter=dot`,
53 files /945 tests pass. Chỉ là baseline các tests có sẵn; draft App đã gỡ, không có tính năng
Agent7702 mới nào của App được xác nhận qua kết quả này.

## Full local regression — 28/09/2026

Người dùng đã yêu cầu tiến hành regression đầy đủ. Đã biên dịch lại từ đầu với output/cache
biên dịch riêng tại `.audit-runs/regression-20260928-0645/`; không xóa hoặc thay bộ artifact cũ.
Không sửa source, test, compiler config hoặc App trong lượt regression này.

| Kiểm tra | Kết quả đã xác minh |
|---|---|
| Clean compilation | 113 source files, Solc 0.8.24, thành công; thời gian 2689.64 giây |
| Solidity suites | **23/23 suites, 367 passed, 0 failed, 0 skipped** |
| Unit executions |355, gồm hai lượt test kế thừa trong các suite liveness |
| Fuzz | 10 tests × 512 lượt; mọi test đạt |
| Invariant | 2 properties × 256 runs, depth 128; mỗi property 32768 calls, 0 reverts |
| Offchain Python | `python -m unittest discover -s scripts/offchain -p "test_*.py"`: 21 tests, OK, exit 0 |
| Formatting | `forge fmt --check`: exit 0 |
| Whitespace |`git diff --check`:pass; Git chỉ nhắc LF/CRLF trên Windows |
| Artifact completeness | Đủ 23 suite artifacts có bytecode và số test ABI đúng kỳ vọng; không còn chỉ ABI cho output mới |
| Source stability | 311 files trong source/dependencies/test/config manifest giữ nguyên SHA-256 trước/sau lượt chạy |
| Discovery từ cache mới | `forge test --offline --list ...`: exit 0, compilation skipped, danh sách đầy đủ |

Config: profile `default`, Solidity 0.8.24, EVM Cancun, optimizer=true/runs=500, viaIR=true,
bytecode hash IPFS, CBOR metadata bật; không filter match/no_match, không SMT checker,
không dynamic test linking. Foundry `1.5.1-v1.5.1`, commit `b0a9dd9ceda36f63e2326ce530c10e6916f4b8a2`.
Không chạy profile `ci` tăng ngân sách 5000 fuzz / 1000×500 invariant trong lượt này.

Hai warning 2018 chỉ gợi ý helper `_signed` trong các test arbitration có thể đổi từ view sang pure;
không phải lỗi biên dịch/test, không cần đổi source để chốt lượt regression.

Lệnh tái hiện tại `C:/Sinera/ATP`:

```powershell
$env:FOUNDRY_PROFILE = 'default'
forge test --offline --summary -vvv --color never `
  --out .audit-runs/regression-20260928-0645/out `
  --cache-path .audit-runs/regression-20260928-0645/cache `
  --fuzz-seed 0x0000000000000000000000000000000000000000000000000000000020260928
```

Thư mục trên hiện chứa artifact đầy đủ để chạy lại nhanh; dùng một thư mục mới nếu cần clean
compile lại từ đầu. Cache compiler mới không sửa cache compiler gốc. Các đường persistence cho
counterexample/test failure vẫn theo default Foundry (`cache/fuzz`, `cache/invariant`,
`cache/test-failures`); không có failure trong lượt này.

### Đối chiếu từng suite

| Suite | Passed | Failed | Skipped |
|---|---:|---:|---:|
| ArbitrationAwardAuthorityTest |19|0|0|
| ArbitrationCaseManagerTest |37|0|0|
| AssetConservationInvariantTest |2|0|0|
| AssetRegistryTest |10|0|0|
| AtomCoreLifecycleTest |39|0|0|
| AtomCoreSellerDelegationTest |27|0|0|
| ATPForkSoakTest |2|0|0|
| ATPMetadataRegistryTest |15|0|0|
| ATPReceiptTest |13|0|0|
| ContractRootEligibilityTest |9|0|0|
| DelegationManagerTest |38|0|0|
| DeployATPTest |14|0|0|
| EscrowVaultTest |22|0|0|
| FeeClaimsTest |11|0|0|
| FundExitAuditTest |12|0|0|
| PolicyConfigV21Test |25|0|0|
| ResolutionManagerTest |12|0|0|
| SessionExecutorTest |16|0|0|
| SettlementCoreIntegrationTest |1|0|0|
| SettlementEngineTest |17|0|0|
| SettlementFeePolicyTest |15|0|0|
| SINTest |4|0|0|
| TimeExecutorTest |7|0|0|
| **Tổng** |**367**|**0**|**0**|

### Bằng chứng local

- [Full Foundry log](../.audit-runs/regression-20260928-0645/forge-test.log).
- [Đối chiếu số test, artifacts và hash source](../.audit-runs/regression-20260928-0645/verification.json): `ok=true`, không có issues.
- [Effective config](../.audit-runs/regression-20260928-0645/effective-config.json) và [compiler details](../.audit-runs/regression-20260928-0645/compiler-config-details.json).
- [Danh sách test từ cache mới](../.audit-runs/regression-20260928-0645/test-list.txt).
- [Source SHA-256 manifest](../.audit-runs/regression-20260928-0645/source-sha256.json).
- [Kiểm tra Python/format độc lập](../.audit-runs/regression-20260928-0645/independent-checks.txt).

Đây là regression **local ATP**. Soak tests dựng stack trong EVM local; deployment tests gọi
harness local, không broadcast. Không chạy fork của deployment live, Privy/real7702, MoonPay
hoặc App. 367 kết quả này bao gồm 27 Seller tests, không cộng thêm 27 một lần nữa; cũng không
đồng nghĩa 158 case IDs của kế hoạch Agent/App/provider đã đạt.

## Công việc còn lại

- Người dùng đã cho phép sửa App; APP-00/01/02/03 bắt đầu ở mức nền tảng,
  xem [bàn giao App](../../Sinera%20App/docs/backend/AGENT_WALLET_IMPLEMENTATION_2026-09-28.md).
  Activation và worker thực thi vẫn chưa được tích hợp.
- Runtime real7702/Privy signer/paymaster, Root Gas Station và fiat MoonPay cần bằng chứng riêng.
- Full local regression ATP đã hoàn tất; review/commit phần test và README là bước tiếp theo riêng.
- Atomic DB quotas/liquidity/index/outbox, UI, canary và mainnet rollout chưa triển khai trong lượt này.
- Duy trì release gates G1…G7; quyền sửa App đến từ chỉ đạo mới, regression ATP không tự mở production.

Kế hoạch App đã review chéo và bổ sung capability theo từng thao tác, auth/ownership route Agent,
kiểm code cả hai Root, pending UserOperation, tách preflight execution-state khỏi quota watermark.

## Khảo sát 7702 cho ví Agent operator (2026-10-10)

Báo cáo đầy đủ:
[`Sinera App/docs/backend/evidence/AGENT7702-20261010/REPORT_VI.md`](../../Sinera%20App/docs/backend/evidence/AGENT7702-20261010/REPORT_VI.md).
Không sửa `src/`, test, README hay cấu hình của repo ATP. Không broadcast gì lên BSC.

- **Contract:** A mang code 7702 không làm thay đổi đường nào của ATP 2.4.
  - `executeCreate` kiểm `msg.sender == operator`, và `msg.sender` vẫn là A.
  - `validateAndConsume` kiểm actor: đường mua là E, đường bán là A.
  - Code chỉ được đọc ở `rootBuyer` và `rootSeller`. Không có `tx.origin`. Tiền không đi tới A.
  - Không cần contract mới. Allowlist implementation đặt ở readiness phía App, vì ATP không đọc code
    của A.
- **Chain 97:** đang chạy quy tắc Prague (header có `requestsHash`). Cả hai RPC công khai đều nhận
  `authorizationList` trong `eth_call` và `eth_estimateGas`. Có code trên chain cho EntryPoint
  v0.7/v0.8, Simple7702, Kernel v3.3, Alchemy SMA-7702 1.0.0/1.1.0, MAv2 và MetaMask DeleGator.
- **Bytecode đã deploy trên anvil fork (prague):** 41/41 kiểm tra đạt.
  - GAS-01: A có 0 BNB; trong một giao dịch type-4 A vừa được nâng cấp vừa gọi `executeCreate`.
  - GAS-02/03: bán bằng `acceptOriginalWithSession`, actor là A.
  - GAS-05: bundle được mined nhưng user operation thất bại và không có Atom.
  - GAS-07: delegation vẫn còn sau lần thất bại.
  - Kernel v3.3 và Alchemy SMA-7702 cho cùng caller.
  - T-13: Root có code 7702 cộng `EITHER_ROOT` thì revert `InvalidRootEligibilityProof`.
- **Ánh xạ test plan:** GAS-01, 02, 03, 05, 07 và BUY-01 mới có **bằng chứng cục bộ**, chưa phải
  Privy thật. G4 vẫn chưa đạt; cần probe live sau khi chủ sản phẩm duyệt (bật sponsorship cho chain 97
  trên Privy, ví Agent TEST).
- **Probe live L-1 (2026-10-10, BSC Testnet, chủ sản phẩm duyệt):**
  - Ví Agent TEST của buyer có 0 BNB và mang signer key quorum của Sinera. Server gửi một giao dịch có
    tài trợ (`SIN.approve(0xdead, 0)`); Privy nâng ví lên **Kernel v3.3** qua EntryPoint v0.7. Tx là
    `0x47fc2f4cf2deaa16ff4d809bb860b3975171686202bf7a4455af26e34d7ad886`.
  - `msg.sender` là ví Agent. Ví vẫn 0 BNB. Code của Root vẫn `0x`.
  - Policy override chặn request ngoài rule. Authorization 7702 không bị policy xét.
  - G4 vẫn chưa đạt: còn thiếu đường ATP qua Privy (L-2).
