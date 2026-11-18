# Triển khai ATP 2.4 trên EVM và Solana

Dùng khi chuẩn bị một deployment mới. Tài liệu này ghi thiết kế custody và trình tự kiểm chứng. Quyết định mở production thuộc [release gates](../ATP_RELEASE_SECURITY_GATES.md). Trước khi ký trên mạng đích, điền toàn bộ địa chỉ công khai, người kiểm soát và tham số còn trống trong hồ sơ deployment. Sau bàn giao, dùng [quy trình vận hành](OPERATIONS_VI.md).

## Quyết định về ví

| Chức năng | EVM | Solana |
|---|---|---|
| Ví triển khai | EOA trả gas và giữ role bootstrap tạm thời. Script bàn giao rồi renounce. | Ví cá nhân trả phí triển khai. Trước initialize, upgrade authority phải là signer của multisig quản trị. |
| Quản trị | Safe quản trị riêng. Phương án đề xuất đặt ATP_ADMIN và ATP_GOVERNANCE tại Safe này. | Squads quản trị riêng. Vault PDA ký initialize qua CPI, trả rent và trở thành Registry.admin. Phương án đề xuất giữ upgrade authority tại cùng multisig. |
| Ba quỹ | Ba Safe contract riêng, Company, Ecosystem, Dispute. | Ba Squads multisig riêng, mỗi multisig có vault PDA riêng. SPL token account nhận phí theo từng mint do vault PDA tương ứng kiểm soát. |
| Ngưỡng | Mỗi quỹ 2/3. Admin đề xuất 2/3 với bộ ký riêng. | Mỗi quỹ 2/3. Admin đề xuất 2/3 với bộ ký riêng. |

Ở giai đoạn đầu, ba quỹ trên mỗi chain cùng dùng bộ A/B/C. Đích đến là Company A/B/C, Ecosystem D/E/F và Dispute G/H/I. Đây là ký hiệu người giữ khóa, mỗi chain có địa chỉ và hồ sơ custody riêng. Nếu cùng người hoặc cùng hệ thống phục hồi kiểm soát nhiều khóa, chín địa chỉ chưa chứng minh được ba bộ ký độc lập. Trong giai đoạn đầu hai người bất kỳ trong A/B/C kiểm soát cả ba quỹ. Ghi nhận tập người kiểm soát admin riêng để cùng một cặp khóa quỹ không đạt ngưỡng admin.

## Hồ sơ đầu vào

| Nhóm | Dữ liệu công khai cần ghi trước khi ký |
|---|---|
| Chung | Mạng, commit và lockfile, phiên bản công cụ, hash artifact, địa chỉ deployer, ngân sách gas/SOL và địa chỉ quản trị. Mỗi quỹ ghi tên, địa chỉ nhận phí, ba người giữ khóa, pubkey, threshold và quyền thực thi ngoài ngưỡng. |
| EVM | EXPECTED_CHAIN_ID, EXPECTED_DEPLOYER, ATP_ADMIN, ATP_GOVERNANCE, ATP_PAUSER, ATP_ISSUER, ATP_EMERGENCY, SIN_INITIAL_HOLDER, SIN_INITIAL_SUPPLY, ATP_USDT, ATP_USDC, ba ATP_*_TREASURY, ATP_SINERA_APPROVAL_AUTHORITY, ATP_SINERA_EXECUTION_AUTHORITY, ATP_CASE_AUTHORITY, ATP_AWARD_MEMBER_1/2/3. |
| Solana | Cluster/genesis hash, program ID và ProgramData PDA, domain 32 byte duy nhất theo deployment, SIN mint, mint được chấp nhận, admin, guardian, config ID, authority profile, award committee, fee snapshot. Với mỗi Squad ghi program ID, multisig PDA, vault index, vault PDA và quyền của thành viên. |

Nguồn bí mật dùng để ký chỉ được cung cấp qua môi trường ký của operator. Hồ sơ bàn giao chỉ chứa dữ liệu công khai.

## EVM · triển khai và bàn giao

1. Đối chiếu chain ID, runtime của các Safe, owners, threshold, modules và quyền của từng địa chỉ. Approval, Execution, Case phải là ba contract khác nhau trên mạng đích. Kiểm thử ERC-1271 và đường gọi của từng vai trò. Award có ba thành viên khác nhau, threshold 2. Committee và quỹ là hai quyết định riêng. Kiểm tra deployer khác các authority/role theo script và tránh gán nhầm treasury hoặc SIN initial holder cho deployer.
2. Từ checkout đã ghim, dùng dependency của repo và Foundry với solc 0.8.24, optimizer 500, viaIR, Cancun. Chạy build, test và diễn tập trên fork của mạng đích. Với đầy đủ biến môi trường của script, chạy mô phỏng trước:
   
   ```sh
   forge build
   forge test
   forge script script/DeployATP.s.sol:DeployATP --rpc-url "$RPC_URL"
   ```
   
   Sau khi kiểm tra kết quả và có quyết định cho mạng đích, operator mới thêm `--broadcast` vào cùng lệnh script. Script dùng DEPLOYER_PRIVATE_KEY và đối chiếu EXPECTED_DEPLOYER.
3. Script tạo SIN mới cho initial holder, dựng Core và Registry, bind Core, pause creation, cấu hình module, hai stablecoin và các role liên contract, đăng ký và activate config. Sau đó script bàn giao năm vai trò vận hành/quản trị theo input và renounce các quyền tạm của deployer.
4. Đọc lại tại block finalized. Kiểm tra runtime và immutable/backlink của từng module, Core.paused(), activeConfigId, ba địa chỉ treasury trong fee policy, supply và initial holder, token admission, ba endpoint và committee. Tái dựng RoleGranted/RoleRevoked và đối chiếu hasRole trên ConfigRegistry, FeePolicy, EscrowVault, AssetRegistry, DelegationManager, SettlementEngine. Kiểm cả quyền contract-to-contract và quyền deployer đã hết.
5. Nếu broadcast gián đoạn, giữ creation đóng, đối chiếu receipt, nonce, code và quyền từng module trước quyết định tiếp tục. Nếu deployment và hồ sơ trùng khớp, governance mới gọi AtomCore.unpauseCreation() theo quyết định release. Ghi block, transaction hash và trạng thái sau mở.

[Script deploy và readback](https://github.com/Archiver-KA/ATP-Protocol/blob/ac22f1664a728c589fa926980dcaaf6003db1af3/script/DeployATP.s.sol) · [Cấu hình Foundry](https://github.com/Archiver-KA/ATP-Protocol/blob/ac22f1664a728c589fa926980dcaaf6003db1af3/foundry.toml) · [Hồ sơ BSC testnet có phạm vi riêng](../../deployments/bsc-testnet-20261008/RESULTS_VI.md)

## Solana · triển khai và bootstrap

1. Dùng Rust 1.99.1, Anchor 0.30.1 và dependency theo lockfile của bản ghim. Chọn program key thật, đối chiếu declare_id!, Anchor.toml, IDL và SDK với program ID. Chạy kiểm tra từ repo:
   
   ```sh
   cargo test --workspace --locked
   ./scripts/check-sbf.sh
   (cd sdk/typescript && npm ci && npm run verify)
   ```
   
   Artifact là target/deploy/atp_solana.so. Diễn tập bootstrap trên devnet với cùng loại Squads signer, gồm cả trả rent và thực thi CPI. Kiểm tra SIN là classic SPL Token, supply dương, đã thu hồi mint authority và freeze authority.
2. Deploy binary qua upgradeable loader với cluster và program key đã duyệt. Đối chiếu genesis, program ID, ProgramData và ELF. Nếu deployer giữ upgrade authority tạm thời, bàn giao cho **vault PDA quản trị** và xác nhận bằng readback trước initialize. Dừng nếu Registry đã tồn tại ngoài dự kiến hoặc authority khác signer đã duyệt.
3. Cấp đủ SOL cho vault PDA admin trả rent. Thực thi initialize(domain) qua Squads. Đọc Registry.admin bằng vault PDA admin, guardian ban đầu bằng admin, sin_mint và domain đúng, paused=true, active_config bằng pubkey mặc định. Bản ghim không có instruction xoay Registry.admin. Giữ địa chỉ vault ổn định khi thay người ký.
4. Admin gọi set_guardian theo địa chỉ đã duyệt và register_token cho từng mint hỗ trợ. Với create_config, dùng ba endpoint Approval/Execution/Case off-curve khác nhau, có data, non-executable, owner khác System Program và có đường ký CPI thực tế. Vault PDA nhận tiền của Squads không mặc nhiên đáp ứng các điều kiện endpoint này. Award là PDA theo config với ba member khác nhau, cần hai member xác thực. Cấu hình role issuer/emergency bằng set_operation_role theo phân công đã duyệt nếu dùng các nghiệp vụ đó.
5. Ghi ba **vault PDA của quỹ** vào company_treasury, ecosystem_treasury và dispute_fee_treasury. Kiểm tra owner và mint của từng SPL token account nhận tiền. Admin gọi activate_config khi creation vẫn pause. Đối chiếu Registry, Config, Award PDA, policy từng mint, guardian, upgrade authority, slot và executable hash theo quy ước SDK (bỏ padding zero cuối ELF). Lưu trusted deployment record độc lập với RPC dùng để xác minh.
6. Sau quyết định mở, admin gọi set_creation_paused(false). Trên devnet thực hiện tạo Atom, settle, claim và đối chiếu tăng số dư ở token account đúng owner/mint. Ghi signature, finalized slot và kết quả. Lặp kiểm tra dữ liệu mạng đích trước mọi quyết định production.

[Program và constraint](https://github.com/Archiver-KA/ATP-Protocol-Solana/blob/fdba698b4fff320155896662cd0a453bd1b5d9e9/programs/atp-solana/src/lib.rs) · [Bootstrap, PDA, claim](https://github.com/Archiver-KA/ATP-Protocol-Solana/blob/fdba698b4fff320155896662cd0a453bd1b5d9e9/docs/INTEGRATION.md) · [Định danh deployment trong SDK](../sdk-solana/getting-started.md)

## Bàn giao cho vận hành

Lưu một bản ghi riêng cho từng chain gồm đầu vào đã duyệt, artifact hash, địa chỉ thực tế, block/slot finalized, receipt/signature từng bước, kết quả đọc lại role/config/custody và trạng thái pause. Ghi người phụ trách từng ví, bộ ký đang có hiệu lực, giai đoạn chuyển giao và nơi tra cứu các claim chưa trả. Khi thay đổi commit, deployment hoặc nền tảng ví, xác minh lại các ràng buộc liên quan trước khi dùng hồ sơ này.

## Ví trọng tài và nguồn quyền phán quyết

Đề xuất ba danh tính trọng tài độc lập J1/J2/J3 cho mỗi chain ngay từ đầu. Ghi người kiểm soát thực tế và public key theo chain. Giữ bộ ký này độc lập với quorum admin và ba quỹ. Ba trường Approval, Execution, Case thuộc đường xử lý tranh chấp riêng. Ba treasury chỉ nhận phí. Việc đổi owner của quỹ không đổi danh sách trọng tài.

| Chain | Dữ liệu triển khai | Kiểm chứng trước bàn giao |
|---|---|---|
| EVM | Điền J1/J2/J3 vào ATP_AWARD_MEMBER_1/2/3. Script tạo ArbitrationAwardAuthority với danh sách bất biến và ngưỡng hai. Mỗi ghế có thể dùng EOA hoặc một ví contract hỗ trợ ERC-1271. | Đọc members(), threshold(), committeeHash() và đối chiếu với authority của ArbitrationCaseManager trong config. Nếu dùng Safe cho một ghế, kiểm tra ERC-1271 trên digest thực tế qua đúng contract gọi. Một Safe chỉ đại diện một ghế. |
| Solana | Truyền J1/J2/J3 vào committee của AuthorityProfile khi create_config. Program tạo Award PDA theo config. Mỗi ghế có thể dùng pubkey Ed25519 hoặc signer PDA do chương trình ví cấp qua CPI. | Đọc Award PDA, config và ba member. Diễn tập hai chứng thực trong cùng đường finalize_award với đúng loại ví dự kiến dùng. Hai proposal Squads đã duyệt riêng chưa chứng minh hai PDA có thể cùng ký trong một lần thực thi. |

Phương án đơn giản để diễn tập là ba EOA trên EVM và ba khóa Ed25519 trên Solana, mỗi ghế do một bên giữ. Nếu cần đổi người giữ khóa mà bảo toàn địa chỉ ghế cho hồ sơ cũ, có thể chọn ví contract/PDA ổn định sau khi xác minh đầy đủ đường ký. Ghi rõ lựa chọn cho từng ghế trong manifest.

[Committee EVM](https://github.com/Archiver-KA/ATP-Protocol/blob/ac22f1664a728c589fa926980dcaaf6003db1af3/src/resolution/ArbitrationAwardAuthority.sol) · [Authority Solana](https://github.com/Archiver-KA/ATP-Protocol-Solana/blob/fdba698b4fff320155896662cd0a453bd1b5d9e9/docs/INTEGRATION.md)
