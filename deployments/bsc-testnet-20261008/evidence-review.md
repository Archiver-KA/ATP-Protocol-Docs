# Đối chiếu độc lập bằng chứng ATP BSC Testnet — 08/10/2026

**PASS trong phạm vi bằng chứng đã lưu.** Review này chỉ đọc file công khai, không gọi RPC, không ký hoặc gửi giao dịch. Cờ finalized được đối chiếu với finalized head và các kiểm tra canonical receipt đã ghi trong từng lần chạy.

| Giai đoạn | Giao dịch thành công, finalized | Gas tBNB |
|---|---:|---:|
| Deploy mới | 44 | 0.0030881634 |
| Cấp token thử | 2 | 0.0000102618 |
| Kiểm thử live | 142 | 0.0050039511 |
| Tổng | 188 | 0.0081023763 |

- Tất cả transaction hash duy nhất giữa ba giai đoạn; receipt status = 1, trạng thái MINED_SUCCESS, finalized = true. Không có receipt revert.
- Live có **600 checks đạt, 0 lỗi; 28 Atom duy nhất, đúng 28 sự kiện tạo và 28 sự kiện kết thúc**. Route 1–8 lần lượt có 9, 2, 1, 4, 2, 4, 3, 3 Atom.
- **43 trường hợp từ chối** có revert data và được thử bằng eth_call, không tính vào 142 giao dịch live.
- **34 fee claims** có sự kiện tạo và thanh toán khớp chính xác Atom, loại phí, config, token, recipient và amount; không trùng hoặc thiếu claim.
- Bốn bộ đếm Atom/escrow/fee claim/asset lock của config mới đều được ghi nhận bằng 0. Cả ba token có totalAccounted = 0 và Vault solvent tại cuối bài thử.
- Không có sự kiện Paused/Unpaused của Core mới trong toàn bộ receipt đã cung cấp; kiểm tra log toàn khoảng từ deploy đến hết live cũng ghi PASS. Core được kiểm tra unpaused trước và sau bài thử.
- Verification v3 ghi **573 checks đạt, 16 runtime khớp đầy đủ**, cùng 36 sự kiện quyền của 6 module AccessControl.

**Giới hạn tại thời điểm review:** bộ test local đầy đủ vẫn đang compile, chưa có `local-validation/summary.json`; review này không xác nhận kết quả bộ test đó. Award thành công trên BSC chưa chạy vì phải chờ 14 ngày sau negotiation deadline. Live đã kiểm tra từ chối award sớm; không xem kết quả fork là giao dịch BSC thật.

Các lần dừng trước được giữ riêng. Bản funding v2 đã chứa receipt của transfer thành công từ lần trước; tổng gas trên không cộng lại file funding thất bại nên không đếm hai lần.

Bằng chứng được đối chiếu:

| File | SHA-256 |
|---|---|
| deployment-transactions.json | `67ddb6f73e9d551776268be1f1ad3e1d29db0c97ae47ff8e27130a5c1dbcd175` |
| funding-results-v2.json | `05c078d614ab1bc1c8897ece3dcfc550326f94c727925c854745487d6c404e1a` |
| live-results.json | `687e2cc4f9515fed2a3a14ddbe417de78d1becb47de1842d2f024ce9b77a6eef` |
