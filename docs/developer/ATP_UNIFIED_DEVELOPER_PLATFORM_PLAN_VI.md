# Kế hoạch nền tảng nhà phát triển thống nhất ATP (EVM + Solana)

Ngày: 2026-11-11. **Tài liệu kế hoạch, phi quy phạm; không phải bằng chứng runtime.**
Verdict phát hành giữ nguyên `LOCAL_CHECKS_PASS / PRODUCTION_PROMOTION_BLOCKED`. Chỉ
[ATP_RELEASE_SECURITY_GATES.md](../ATP_RELEASE_SECURITY_GATES.md) được nói gate nào mở hay đóng;
kế hoạch này không đóng gate nào, không chọn deployment và không cấp quyền ký hay gửi giao dịch.
Quyền hạn tài liệu theo [chỉ mục](../ATP_DOCUMENTATION_INDEX.md). Cổng thông tin:
[README](README.md).

## 1. Mục tiêu và thứ tự

**Mục tiêu.** Cung cấp một bề mặt dành cho nhà phát triển (tài liệu, ví dụ, explorer,
playground, dashboard) dùng chung cho EVM và Solana, mà không che giấu những khác biệt có
ý nghĩa bảo mật giữa hai chain.

**Thứ tự bắt buộc.**

1. **Đưa client TypeScript của ATP Solana tới mức tương đương giao diện nhà phát triển với EVM
   SDK**: cùng nhóm thao tác (verify, read, prepare, simulate, write tường minh, readback), cùng
   nguyên tắc không ký ngầm, có kiểm thử và tài liệu tương ứng. Công việc này đang diễn ra ở
   repo Solana và nằm ngoài phạm vi tài liệu này.
2. **Chỉ sau đó** mới xây lớp truy cập thống nhất (mục 3), rồi Explorer và Playground (mục 4, 5),
   cuối cùng Dashboard (mục 6).

Lý do: một lớp trừu tượng dựng trên một client chưa có xác minh sẽ sao chép lỗi giữa hai chain và
làm mờ nơi trách nhiệm kiểm tra thuộc về. EVM SDK là chuẩn tham chiếu vì đã có thiết kế,
kiểm thử và CI (xem Gate (a)).

Các bề mặt đã có thể dùng ngay chỉ gồm tài liệu EVM và ví dụ EVM. Phần Solana trong cổng thông tin
hiện là placeholder: [docs/sdk-solana/README.md](../sdk-solana/README.md) sẽ do lượt viết sau tạo.

## 2. Tình trạng hiện tại (dữ kiện đã kiểm tra, 11/11/2026)

| Hạng mục | Dữ kiện |
|---|---|
| EVM SDK | `@sinera/atp-sdk` 0.1.0, tài liệu: [docs/sdk](../sdk/README.md); đồng bộ pin tại [pin-sync-2026-11-11](../sdk/pin-sync-2026-11-11.md) |
| Baseline EVM | Hợp đồng `ba2491a` nằm trên `main`; SDK ở nhánh `claude/jolly-meitner-6o0hao` tại `9a0c40e`, **chưa merge, chưa publish npm** |
| CI | Run 43061521006 (ATP SDK verification, `9a0c40e`): success; 82 test SDK, 13 integration, 383 test Foundry |
| Solana | Repo `ATP-Protocol-Solana` ghi rõ là implementation candidate, chưa deploy, program ID trong `Anchor.toml` là địa chỉ phát triển cục bộ; SDK TypeScript của repo này đã chạy với chương trình SBF trên validator cục bộ trong CI (12/11, xem [xác minh runtime](../sdk-solana/runtime-verification-2026-11-12.md)); chưa merge |
| Deployment EVM | Chỉ có hồ sơ testnet BSC (chain 97) có ngày tháng, xem [deployments/bsc-testnet-v24](../../deployments/bsc-testnet-v24/README.md); là bằng chứng lịch sử, không phải deployment được phép cho thao tác thật |

## 3. Lớp truy cập thống nhất (Unified Access Layer)

### 3.1 Nguyên tắc

- Là **adapter mỏng** trên hai SDK theo chain; không chứa logic giao thức, không tự suy ra trạng
  thái ATP từ dữ liệu ứng dụng.
- Không có hành vi ngầm: import, khởi tạo client, `prepare`, `simulate` không ký, không gửi, không
  chọn mạng hay deployment. `write` là bước duy nhất gửi và cần ví do người gọi cung cấp.
- Mọi kết quả đọc mang theo provenance (chain, vị trí khối/slot, mức finality, thời điểm quan sát).
- Khi hai chain khác nhau về nghĩa, giao diện phải **để lộ** khác biệt, không làm phẳng.

### 3.2 Giao diện chung (bản phác thảo thiết kế, chưa phải API đã triển khai)

```ts
type ChainFamily = 'evm' | 'solana';

interface AtpAccess<L extends Locator, D extends DeploymentRef, P extends Prepared, W> {
  readonly family: ChainFamily;
  verifyDeployment(d: D, opts?: ReadPolicy): Promise<VerifiedDeployment>;
  read: { atom(locator: L, opts?: ReadPolicy): Promise<AtomView> };
  prepare(action: ActionRequest, ctx: PrepareContext): Promise<P>;   // không ký, không gửi
  simulate(p: P): Promise<Simulation<P>>;                            // chỉ đọc
  write(s: Simulation<P>, signer: W): Promise<Submitted>;            // bước gửi duy nhất, tường minh
  waitAndReadback(s: Submitted, opts?: ReadbackPolicy): Promise<Readback>;
}
```

Ánh xạ sang EVM SDK hiện có (đã kiểm tra tên trong source `9a0c40e`): `verifyDeployment` ↔
`read.verify`, `read.atom` ↔ `read.atom`, `prepare` ↔ `prepare.call/creation/...`, `simulate` ↔
`simulate`, `write` ↔ `write`, `waitAndReadback` ↔ `waitAndReadback`. Phía Solana (`@sinera/atp-solana-sdk` 0.1.0): `verifyDeployment` ↔ `read.verify`, `read.atom` ↔
`read.atom`, `prepare` ↔ `prepare.*` (29 instruction công khai), `simulate`, `write`,
`waitAndReadback` cùng tên. Chi tiết ở [tài liệu SDK Solana](../sdk-solana/api-reference.md).

Kiểu dùng chung chỉ gồm phần thật sự giống nhau: `ReadPolicy` (mức finality yêu cầu, độ tuổi tối đa),
`AtomView` (trạng thái công khai của lõi, outcome, provenance), `Simulation`, `Submitted`
(định danh giao dịch + bản prepared), lỗi có mã (`INVALID_INPUT`, `DEPLOYMENT_MISMATCH`,
`OUTCOME_UNKNOWN`, ...). `Prepared` và `Locator` là kiểu **gắn nhãn theo family** (discriminated
union), không phải kiểu chung.

### 3.3 Định dạng locator theo chain

| | EVM (đã có) | Solana (đề xuất, xác nhận ở lượt Solana) |
|---|---|---|
| Bộ ba nhận dạng | `{ chainId, atomCore, atomId }` (`AtomLocator`) | `{ cluster, programId, atom }` với `cluster` nhận dạng bằng genesis hash, không dùng tên cụm |
| Chuỗi chuẩn hóa | `evm:<chainId>:<atomCore>:<atomId>` | `solana:<genesisHash>:<programId>:<atomAddress>` |
| Quy tắc | Giữ nguyên locator gốc và config binding của Atom lịch sử; không gán lại Core hiện hành | Tương tự: không suy cụm từ tên RPC; program ID là phần của danh tính |

Chuỗi chuẩn hóa chỉ là biểu diễn để truyền và hiển thị; parser phải kiểm tra từng trường và từ chối
khi thiếu hoặc không khớp deployment đã chọn. Tên mạng và catalogue địa chỉ **không** được chọn tự
động (khớp quy tắc của EVM SDK).

### 3.4 Những gì KHÔNG được trừu tượng hóa

1. **Định dạng chữ ký.** EVM dùng EIP-712 (`ATP` / `2.4.0` / chain / hợp đồng xác minh: Core cho
   intent, ACM cho eligibility và dispute), kèm ERC-1271 cho ví hợp đồng. Solana dùng gói thông điệp
   riêng băm SHA-256 và xác thực bằng chỉ lệnh Ed25519 gốc đặt trước chỉ lệnh ATP (README repo
   Solana nêu: "distinct Solana message format, not EIP-712"). Không có hàm `sign()` chung; payload
   cần ký được trả về nguyên dạng theo family để ví/thiết bị của người dùng hiển thị chính xác.
   Khả năng EIP-7702/ERC-1271 không kế thừa sang Solana.
2. **Mô hình finality.** EVM: `finalized/safe/latest`, kiểm hash khối chuẩn (canonical), reorg là
   lỗi `REORG`. Solana: commitment `processed/confirmed/finalized` theo slot. "Đã được đưa vào" khác
   "ATP FINALIZED" khác "finality của chain"; ba khái niệm này phải giữ riêng trong kết quả.
3. **Danh tính Atom.** EVM: `atomId(chainId, core, rootBuyer, salt)` là hash độc lập với thứ tự toàn
   cục và điều khoản intent. Solana: Atom là PDA seeds `"atom", buyer, salt` theo
   docs/INTEGRATION.md của repo Solana. Hai nơi không có hàm danh tính chung; cùng một cặp
   buyer/salt cho ra hai Atom khác nhau trên hai chain. Salt đã dùng là tombstone (tái dùng không
   được phép), bất kể chain.
4. **Đơn vị và độ rộng số.** EVM `uint256`/bigint; Solana `u64` (từ chối giá trị vượt phạm vi,
   không cắt). Số tiền luôn là đơn vị gốc của token.
5. **Token, ví, thanh toán.** Không có bridge hay ánh xạ số dư SIN giữa chain; Solana chỉ dùng SPL
   Token cổ điển.
6. **Mô hình lỗi và phí giao dịch.** Mã lỗi giao thức có thể ánh xạ chung ở mức nhóm, nhưng nội dung
   gốc (revert data EVM, lỗi chương trình Solana) được giữ nguyên đính kèm.
7. **Bộ nhận dạng deployment.** EVM: hash runtime đầy đủ của từng module; Solana: program ID, cụm,
   upgrade authority và cấu hình. Không quy về một "deployment hash".

### 3.5 Hợp đồng hành vi chung

- `prepare` chỉ kiểm tra và đóng gói; mọi quyết định cuối cùng thuộc on-chain.
- `simulate` chỉ đọc, ghi nhận khối/slot dùng cho mô phỏng.
- `write` yêu cầu `Simulation` do chính lớp này tạo và kiểm tra lại chain/tài khoản trước khi gửi.
- `OUTCOME_UNKNOWN` buộc đối soát trước khi thử lại; không bao giờ tự tạo salt mới hay lặp lại giao
  dịch mua.

## 4. Network Explorer — đặc tả chức năng (v1: chỉ đọc)

**Mục đích.** Cho người dùng kiểm tra một deployment và đọc một Atom theo locator.

| | Nội dung |
|---|---|
| Đầu vào | (1) Deployment do người dùng cung cấp hoặc chọn từ bằng chứng đã được chấp nhận (EVM: chainId, configId, deploymentBlock, địa chỉ + runtimeHash đầy đủ mỗi module; Solana: cụm, program ID, cấu hình) (2) Locator của Atom (3) Chính sách đọc: finality, độ tuổi tối đa |
| Chức năng 1: verify deployment | Gọi `verifyDeployment`; hiển thị từng ràng buộc đã khớp/không khớp, khối/slot quan sát, mức finality. Không coi hash đọc từ RPC tùy ý là bằng chứng danh tính |
| Chức năng 2: read Atom | Gọi `read.atom`; hiển thị trạng thái công khai của lõi, outcome, config, chế độ hoàn thành, receipt projection, provenance. Hạn chót riêng tư được báo là "không có sẵn", không suy đoán |
| Đầu ra | Kết quả có cấu trúc + nguồn (chain, khối, hash, finality, thời điểm quan sát); liên kết tới bằng chứng deployment |
| Trạng thái lỗi | RPC lỗi (khác "không tìm thấy"); `DEPLOYMENT_MISMATCH`; `REORG`; `STALE_BLOCK` (quá cũ/tương lai); chain không khớp; nhà cung cấp không hỗ trợ đọc theo hash khối (không hạ cấp âm thầm xuống `latest`); locator sai định dạng; deployment không có bằng chứng kèm theo |
| Ranh giới tin cậy | Explorer tin RPC nhà cung cấp cho dữ liệu thô nhưng xác minh runtime/config ràng buộc và hash khối; không tin metadata URI (không tự tải); không lưu khóa; không ghi lên chain |
| Ngoài phạm vi v1 | Tìm kiếm toàn mạng, lập chỉ mục, thống kê, dựng lại hạn chót riêng tư, bất kỳ thao tác ghi |

## 5. Interactive Playground — đặc tả chức năng (v1: prepare + simulate, không ký)

**Mục đích.** Cho phép dựng một giao dịch, xem calldata hoặc chỉ lệnh, và mô phỏng. **Không giữ
khóa, không ký, không gửi trong v1.**

| | Nội dung |
|---|---|
| Đầu vào | Deployment đã chọn (như mục 4); hành động thuộc allowlist công khai của SDK; tham số; địa chỉ/khóa công khai của bên gọi (không phải bí mật); chữ ký đã có nếu người dùng dán từ nguồn ngoài |
| Chức năng 1: prepare | EVM: `prepare.*` trả calldata, số tiền approve riêng, typed data, phí và Atom ID dự đoán. Solana: `prepare.*` trả instruction chưa ký, account metas, message cần ký, danh sách signer và ước lượng kích thước (chặn ở 1.232 byte); không có bước approve |
| Chức năng 2: inspect | Hiển thị calldata đã giải mã (EVM) hoặc danh sách chỉ lệnh/tài khoản (Solana) và payload cần ký ở dạng nguyên bản để người dùng tự mang sang ví |
| Chức năng 3: simulate | `simulate` chỉ đọc tại khối/slot được ghi; hiển thị kết quả giải mã hoặc lỗi giao thức giải mã được; nêu rõ trạng thái có thể đổi trước khi được đưa vào |
| Đầu ra | Bản prepared (xuất được dưới dạng JSON để công cụ ký riêng dùng), kết quả mô phỏng, provenance, cảnh báo |
| Trạng thái lỗi | Đầu vào không hợp lệ (`INVALID_INPUT`, kiểm tra trước khi gọi RPC); `CHAIN_MISMATCH`; `DEPLOYMENT_MISMATCH`; `PROTOCOL_REVERT`; kiểm tra admission thất bại (asset id không chuẩn, snapshot phí ngoài SIN/150 và SUPPORTED_STABLECOIN/250, authority endpoint rỗng hoặc là EOA EIP-7702); mô phỏng thành công nhưng không đảm bảo kết quả khi gửi |
| Ranh giới tin cậy | Mọi thứ do trình duyệt/máy chủ playground tạo chỉ là đề xuất. Người dùng phải kiểm tra payload ở ví của mình. Playground không bao giờ nhận private key, seed, hay ủy quyền ký; không đặt `write` trong giao diện v1 |
| Quyền | Không có quyền ghi trong v1. Nếu sau này thêm gửi giao dịch, cần Gate (d) và phê duyệt riêng cho từng thao tác |

## 6. Developer Dashboard — kế hoạch (PLANNED, chưa thiết kế chi tiết)

> **Cập nhật 12/11/2026.** Mục 4, 5 và 6 mô tả trạng thái ngày 11/11. Từ đó đã có hai ứng dụng
> được dựng (dashboard nội bộ và cổng nhà phát triển); xem
> [trạng thái dashboard 12/11](dashboard-status-2026-11-12.md) và
> [cập nhật 13/11](dashboard-status-2026-11-13.md). Ghi chú này không đổi trạng thái
> gate nào trong mục 7.

Phạm vi dự kiến: khóa API, tài khoản, phân tích sử dụng, thanh toán. Hiện **không có** thiết kế,
mã nguồn hay quyết định sản phẩm.

Ràng buộc đã đặt ra từ bây giờ:

- Khóa API của dashboard là thông tin xác thực truy cập dịch vụ của chúng ta, **không phải** khóa
  ký on-chain; dashboard không lưu, không sinh, không nhập khóa ký.
- Phân tích chỉ dựa trên dữ liệu đọc công khai/số liệu sử dụng của chính dịch vụ; không được trình
  bày như bằng chứng giao thức hoặc trạng thái gate.
- Thanh toán/billing là sản phẩm riêng, nằm ngoài giao thức ATP, không thay đổi phí giao thức.
- Chỉ bắt đầu sau khi các gate ở mục 7 đạt và một tài liệu yêu cầu sản phẩm riêng được duyệt.

## 7. GATES

Các thao tác được nâng cấp (vận hành thật) và dashboard chỉ được tiến hành khi **cả bốn** gate sau
đều đạt. Đây là điều kiện của kế hoạch này, không phải gate G0–G9 của tài liệu phát hành; hai hệ này
độc lập, và việc đạt các gate ở đây không thay đổi verdict phát hành.

| Gate | Điều kiện | Trạng thái hiện tại | Bằng chứng |
|---|---|---|---|
| (a) | EVM SDK có CI xanh tại một baseline nguồn đã công bố | **Đạt trên nhánh, chờ merge** | Run 43061521006 (workflow "ATP SDK verification", job `verify`) conclusion success trên nhánh `claude/jolly-meitner-6o0hao` tại `9a0c40e`, pin `ba2491a`; 82 test SDK + 13 integration + 383 test Foundry. Kiểm tra qua GitHub API ngày 11/11/2026. **Chưa merge vào `main` và chưa publish**, nên chưa tính là baseline đã công bố. (`ba2491a` đã nằm trên `main`; các commit SDK thì chưa.) Run 43060881662 trước đó (`dfc24d1`) thất bại do digest bytecode cũ, đã sửa ở `de8e56b`. **Cập nhật 12/11:** pin chuyển sang `8782011` (thư viện dùng chung, kiểm tra fee SIN khi kích hoạt config); run 43142188454 xanh tại `1c8fc15`; vẫn chưa merge. Xem [ghi chú 12/11](../sdk/pin-sync-2026-11-12.md). **Cập nhật sau merge 12/11:** đã merge vào `main` (`ac22f16`), CI trên `main` xanh (run 43231707370); gói npm chưa publish. Xem [trạng thái merge](merge-status-2026-11-12.md) |
| (b) | SDK TypeScript Solana có API và xác minh tương đương | **Đạt trên nhánh: API, kiểm thử và chạy với chương trình thật trên validator cục bộ trong CI; chưa merge; còn thiếu các luồng cần thời gian dài/award** | SDK `@sinera/atp-solana-sdk` 0.1.0 trên nhánh `claude/jolly-meitner-6o0hao` của ATP-Protocol-Solana, tài liệu tại `a81eb6f`: khớp byte với vector sinh từ Rust; job `sdk` xanh. **Cập nhật 12/11:** job `sdk-runtime` (bắt buộc, gating) chạy SDK với chương trình SBF đã biên dịch trên `solana-test-validator` (Agave 4.4.1) qua RPC thật: 14 luồng, 60 giao dịch, tất cả pass; run 43227800679 xanh tại `a81eb6f`, bằng chứng chép từ run 43226432970 tại `d48faf7` và đã lưu trong repo Solana. Hash thực thi của SDK là SHA-256 của `.so` đã cắt các byte 0 ở cuối (không phải hash file thô). Chương trình cũng chạy các chiến dịch audit 11/11 trên native processor và bytecode SBF (xem [hồ sơ xác minh](../sdk-solana/verification-and-implementation-record.md) và [xác minh runtime 12/11](../sdk-solana/runtime-verification-2026-11-12.md)). **Còn thiếu:** `finalize_award` (chờ 14 ngày, validator không tua được Clock), mốc deadline chính xác và timeout dài, accept/revision/confirm do delegate thực hiện qua session, root off-curve, reorg/broadcast bị rơi/ví thật/devnet-mainnet; chương trình chưa deploy, chưa audit ngoài, chưa có phê duyệt production; chưa merge vào `main`. Verdict phát hành không đổi. **Cập nhật sau merge 12/11:** đã merge vào `main` (`3d778b4`), CI trên `main` xanh gồm `sdk-runtime` (run 43231749320); chương trình chưa deploy |
| (c) | Tồn tại một deployment được phép cho các thao tác nâng cấp | **Chưa đạt** | Không có deployment được cấp phép. Chương trình Solana chưa deploy (README repo Solana). Hồ sơ testnet BSC chỉ là bằng chứng có ngày tháng; creation đã bị pause theo hồ sơ 20/09; G7/G8/G9 vẫn BLOCKED theo tài liệu gates |
| (d) | Bước ký và gửi có phê duyệt tường minh | **Chưa đạt / theo thiết kế** | SDK không bao giờ ký ngầm: chỉ `write` gửi, cần ví do người gọi cung cấp và simulation tạo bởi SDK. Playground v1 không có đường ký. Chưa có quy trình phê duyệt thao tác nào được định nghĩa hay cấp |

Quy tắc áp dụng: một gate ở trạng thái "đạt trên nhánh" hoặc "đang thực hiện" **không** được tính là
đạt. Trạng thái bảng trên phải được cập nhật bằng một tài liệu có ngày mới, không sửa lịch sử.

## 8. Trình tự thực hiện và đầu ra

| Bước | Nội dung | Điều kiện |
|---|---|---|
| 0 | Tài liệu EVM, ví dụ EVM, cổng thông tin, bản ghi đóng BH (đã có trong lượt này) | Hoàn tất mức tài liệu |
| 1 | Hoàn thiện client Solana tới mức tương đương và viết `docs/sdk-solana` | Lượt Solana; Gate (b) |
| 2 | Merge và công bố baseline EVM SDK | Quyết định của chủ sở hữu; Gate (a) |
| 3 | Thiết kế chi tiết và dựng lớp truy cập thống nhất, chỉ đọc + prepare + simulate | Bước 1 và 2 |
| 4 | Explorer v1 rồi Playground v1 (không ký) | Bước 3 |
| 5 | Mở rộng sang thao tác thật và Dashboard | Cả bốn gate; yêu cầu sản phẩm riêng |

## 9. Rủi ro và điều chưa biết

- Hình dạng API Solana chưa cố định; giao diện ở 3.2 có thể phải đổi.
- Locator Solana (3.3) là đề xuất cần xác nhận theo chương trình thực tế.
- Playground chạy trong trình duyệt mở rộng bề mặt tấn công (XSS có thể đổi payload hiển thị);
  yêu cầu hiển thị payload nguyên bản và kiểm tra ở ví là biện pháp chính.
- Chưa có quyết định nào về lưu trữ, danh tính người dùng hay hạ tầng lưu trú.
- Không mục nào ở đây đã được thực thi: chưa có bản dựng Explorer/Playground/Dashboard, chưa chạy
  chống lại RPC hay testnet.
