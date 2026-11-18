# Vận hành ATP 2.4 trên EVM và Solana

Áp dụng sau [bàn giao deployment](DEPLOYMENT_VI.md). Dùng manifest của đúng chain và các địa chỉ đã đối chiếu tại block/slot finalized. Mỗi lần ký, đối chiếu chain, ví đang thực thi, contract/program đích, phương thức, tham số, token/mint, số tiền và người nhận với đề xuất. Đọc lại state sau thực thi trước khi chuyển sang bước kế tiếp.

## Quyền và phạm vi ảnh hưởng

| Thành phần | EVM | Solana |
|---|---|---|
| Admin | DEFAULT_ADMIN_ROLE theo từng module trên sáu contract. Có thể cấp/thu hồi role thuộc phạm vi quản lý. Governance quản lý config và mở lại creation. | Registry.admin ghi khi initialize. Admin quản lý config, mint admission, guardian và unpause. Loader upgrade authority nằm trong ProgramData và có quyền thay binary. |
| Dừng tạo Atom | Pauser hoặc governance gọi pauseCreation(). Governance gọi unpauseCreation(). Token guardian có thể disable stablecoin cho Atom mới. | Guardian hoặc admin gọi set_creation_paused(true). Admin mở lại. Guardian có thể tắt admission của mint ngoài SIN. |
| Quỹ | Safe contract là recipient. Thẩm quyền chi do owners, threshold và module của Safe quyết định. | Vault PDA của Squads là owner của SPL token account nhận phí. Thành viên, quyền vote/execute, config authority và spending limit quyết định quyền thực tế. |
| Trọng tài | Authority profile và committee theo config. | Authority profile và Award PDA theo config. |

Pause chặn tạo mới. Theo bytecode đã ghim, Atom hiện hữu tiếp tục settlement với cấu hình đã ràng buộc. Vai trò emergency chỉ cho xử lý phần dư theo ràng buộc của vault. Quản trị cấu hình hoặc đổi người ký quỹ không sửa người nhận phí của Atom cũ. Trên Solana, các bảo đảm của program phụ thuộc vào binary mà upgrade authority kiểm soát.

## Thu phí và đối soát

1. Từ Atom đã settlement, đọc config, token/mint, số phải trả, recipient snapshot và khoản còn claim. Đối chiếu từng quỹ. Theo dõi riêng số đang nằm trong escrow, số đã thành claim và số đã về quỹ.
2. EVM: bất kỳ relayer nào có thể gọi EscrowVault.claimFee(atomId, kind) cho COMPANY, ECOSYSTEM hoặc DISPUTE. Đích chuyển tiền được ghi trong claim. Lưu receipt thành công, số dư ERC-20 trước/sau và trạng thái claim tại block xác nhận.
3. Solana: gọi claim_fee(leg) với 0 Company, 1 Ecosystem, 2 Dispute. Truyền đúng Atom, Config, vault và SPL token account có mint của Atom và owner bằng treasury trong snapshot. Lưu signature, số lượng base unit, balance delta và claim đã về 0 tại finalized slot.
4. Nếu giao dịch timeout, đọc receipt/signature và trạng thái claim trước khi thử lại. Nếu đồng thời có relayer khác hoàn tất, ghi giao dịch thực sự chi trả. Nếu owner/mint/recipient lệch manifest, dừng ký và tra cứu đúng snapshot.
5. Chi tiền từ quỹ là giao dịch riêng của Safe hoặc Squads. Người ký kiểm tra địa chỉ người hưởng, token/mint, số base unit, quyền delegate/allowance đi kèm và số dư sau chi. Hồ sơ chi lưu đề xuất, phê duyệt, giao dịch thực thi và số dư cuối.

[Vault và claim EVM](https://github.com/Archiver-KA/ATP-Protocol/blob/ac22f1664a728c589fa926980dcaaf6003db1af3/src/settlement/EscrowVault.sol) · [Claim và snapshot Solana](https://github.com/Archiver-KA/ATP-Protocol-Solana/blob/fdba698b4fff320155896662cd0a453bd1b5d9e9/programs/atp-solana/src/lib.rs)

## Chuyển từ bộ ký chung sang ba bộ ký độc lập

| Quỹ trên từng chain | Trước | Sau | Định danh phải giữ nguyên |
|---|---|---|---|
| Company | A/B/C, 2/3 | A/B/C, 2/3 | Safe hoặc vault PDA Company |
| Ecosystem | A/B/C, 2/3 | D/E/F, 2/3 | Safe hoặc vault PDA Ecosystem |
| Dispute | A/B/C, 2/3 | G/H/I, 2/3 | Safe hoặc vault PDA Dispute |

Giữ nguyên ba ví quỹ và treasury của ATP trong suốt quá trình. Sáu người ký mới là phương án khi Company giữ lại A/B/C. Bàn giao lần lượt Ecosystem, Dispute rồi kiểm tra lại Company. Ghi trạng thái từng quỹ riêng: chưa chuyển, đang chuyển hoặc đã nghiệm thu.

**Trước mỗi quỹ.** Đọc lại owner/member, threshold, quyền kiểm soát cấu hình, đường thực thi ủy quyền, nonce hoặc transaction index, các đề xuất đang chờ và token allowances/delegates còn hiệu lực. Xử lý đề xuất cũ theo quyết định của chủ quỹ trước khi đổi. Xác minh địa chỉ khóa mới bằng thử ký thông điệp dành riêng cho bàn giao; không dùng seed phrase làm bằng chứng. Đối chiếu người thực sự kiểm soát khóa và phương tiện phục hồi. Dừng nếu thiếu quorum hiện hành hoặc thiếu người có quyền thực thi giao dịch kế tiếp.

**Safe trên EVM.** Thay từng owner bằng swapOwner. Mỗi lần thay giữ ba owner và threshold bằng 2. Ví dụ Ecosystem: A→D, B→E, C→F. Mỗi giao dịch được duyệt bởi quorum **đang có hiệu lực khi thực thi**. Đọc getOwners(), getThreshold(), nonce và sự kiện sau mỗi lần. Kiểm tra danh sách module, guard, fallback handler và các quyền chi đã cấp. Trước khi ký giao dịch tiếp theo, đối chiếu owner mới đã có thể tham gia quorum. [Safe swapOwner](https://docs.safe.global/reference-smart-account/owners/swapOwner) · [Safe account](https://docs.safe.global/advanced/smart-account-concepts)

**Squads trên Solana.** Dùng config transaction của đúng multisig để thay membership. Với Squads v4 hỗ trợ danh sách config actions, diễn tập trên devnet việc thêm một member mới rồi xóa một member cũ trong **cùng giao dịch thực thi nguyên tử**, giữ threshold 2 và bảo toàn quyền initiate/vote/execute cần thiết. Mô phỏng đúng phiên bản program, thứ tự và quyền của hai member. Nếu công cụ đang dùng chỉ cho đổi bằng hai giao dịch riêng, dừng và duyệt rõ bộ ký trung gian trước khi thực hiện. Đọc lại multisig PDA, members, permissions, threshold, config authority, giới hạn chi và vault index/PDA sau mỗi lần. Đối chiếu lại đề xuất đang chờ sau thay đổi cấu hình. [Squads multisig](https://docs.squads.so/main/development/typescript/accounts/multisig) · [Squads settings](https://docs.squads.so/main/navigating-your-squad/settings)

**Nghiệm thu.** Từng quỹ có ba người giữ khóa đã xác minh, threshold 2, và bộ người kiểm soát độc lập với hai quỹ còn lại. Kiểm tra quyền ngoài luồng owner/voter, đặc biệt Safe module hoặc Squads config authority/spending limit còn do bộ cũ kiểm soát. Thử một đề xuất vô hại bằng quorum mới và xác nhận thực thi. Kiểm tra ba địa chỉ treasury, số dư, claim cũ và quyền admin ATP so với trước khi chuyển. Lưu tx hash/signature, block/slot, ảnh chụp state trước/sau và xác nhận bàn giao. Nếu một bước thất bại, lấy state on-chain xác định bộ ký hiện hành; chỉ bộ có quyền tại thời điểm đó mới có thể sửa tiếp.

## Sự cố và khôi phục

| Sự cố | Hành động và giới hạn |
|---|---|
| Lộ một khóa quỹ 2/3 | Kiểm kê mọi ví có khóa đó, kiểm tra module/delegate/đường cấu hình riêng. Nếu quorum sạch còn đủ, thay khóa và kiểm tra đề xuất đang chờ. Ở giai đoạn dùng chung phải xử lý cả ba quỹ. |
| Mất quorum hoặc đối phương đạt ngưỡng quỹ | Dừng phê duyệt và gửi thêm tiền vào quỹ bị ảnh hưởng. Kiểm kê số dư, quyền chi và claim theo từng Atom. Nếu địa chỉ đã mất kiểm soát, governance có thể chuẩn bị policy/config mới cho Atom tương lai. Claim cũ vẫn gắn với địa chỉ cũ. ATP admin không thể khôi phục quorum quỹ. |
| Lộ deployer | Kiểm tra giai đoạn bootstrap. EVM rà soát lịch sử role trên cả sáu module, grants ngoài dự kiến, treasury và SIN holder. Solana đọc ProgramData.upgrade_authority và Registry.admin. Chỉ coi deployer là payer sau khi xác minh mọi quyền thực tế đã bàn giao. |
| Admin EVM bị chiếm | Pauser có thể đóng creation, nhưng admin có thể cấp governance và mở lại. Kiểm tra grants/revokes, config, module, stablecoin và role mới. Nếu còn quyền admin sạch trên từng module, cấp và xác minh admin thay thế rồi thu hồi quyền cũ và quyền phát sinh tại từng module. Nếu không còn admin sạch, deployer đã renounce không có đường lấy lại mặc định. |
| Admin Solana bị chiếm | Guardian có thể pause creation, nhưng admin có thể unpause hoặc thay guardian. Nếu còn quorum sạch của Squad, khôi phục custody bằng đổi member trong cùng Squad. Bản ghim không có instruction thay Registry.admin. Nếu upgrade authority cũng bị chiếm, xác minh lại ELF và mọi tài sản còn do program kiểm soát trước khi tin vào các invariant cũ. |

Khi có thay đổi config hoặc authority, phân loại Atom theo config tại thời điểm tạo. Chỉ mở lại creation sau khi đối chiếu được quyền hiện hành, binary/module, treasury, số dư và nghĩa vụ đang mở. Lưu quyết định cùng bằng chứng theo [hồ sơ release](../ATP_RELEASE_SECURITY_GATES.md).

## Ký phán quyết, thay hoặc mất khóa trọng tài

1. Từ Atom đang tranh chấp, đọc config đã snapshot và committee thuộc config đó. Đối chiếu chain/domain, Atom, thời điểm đủ điều kiện award, decision và phân bổ tài sản, evidence hash, context hash cùng hạn validUntil. Hai trọng tài xác nhận độc lập cùng nội dung trước khi ký. Hết thời gian chờ chỉ mở quyền nộp phán quyết.
2. EVM dùng digest của CaseManager và proof của đúng hai member khác nhau. Solana dùng gói award của deployment và hai danh tính khác nhau trong committee. Relayer gửi giao dịch có thể là bên khác. Sau thực thi, đọc kết quả terminal, phân bổ escrow, khoản phí và trace/proof hash tại block hoặc slot finalized. Phí tranh chấp thuộc treasury đã snapshot.
3. Khi mất một ghế, hai ghế còn kiểm soát được vẫn có thể tạo quorum cho vụ hợp lệ. Kiểm kê mọi Atom còn mở thuộc committee cũ. Nếu ghế là ví có cơ chế phục hồi nội bộ và còn quorum sạch, thay người giữ khóa trong ví rồi xác minh đường ký với cùng địa chỉ.
4. Khi đổi **địa chỉ ghế**, EVM cần AwardAuthority và CaseManager mới cùng config mới; Solana cần config mới với committee và Award PDA mới. Config mới áp dụng cho Atom mới. Duy trì quorum cũ cho các vụ còn mở. Nếu mất hai ghế, đường award của committee cũ mất quorum; chỉ các đường đồng thuận sẵn có, khi đủ điều kiện, còn có thể dùng. Nếu đối phương kiểm soát hai ghế, họ có thể phê chuẩn award đủ điều kiện cho Atom gắn committee đó. Dừng tạo Atom mới khi cần, kiểm kê các vụ bị ảnh hưởng và thông báo các bên. Pause hoặc đổi config không thu hồi quyền award đã snapshot.

[CaseManager EVM](https://github.com/Archiver-KA/ATP-Protocol/blob/ac22f1664a728c589fa926980dcaaf6003db1af3/src/resolution/ArbitrationCaseManager.sol) · [Program Solana](https://github.com/Archiver-KA/ATP-Protocol-Solana/blob/fdba698b4fff320155896662cd0a453bd1b5d9e9/programs/atp-solana/src/lib.rs) · [Phạm vi kiểm thử award trên validator](../sdk-solana/award-runtime-2026-11-15.md)
