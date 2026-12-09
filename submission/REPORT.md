# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock`, model `qwen/qwen3-coder-30b-a3b-instruct` (chạy offline 0 USD theo `results/preflight.json` và `results/llm_usage.jsonl`). |
| Lý do chọn ngưỡng trước val | Dùng ngưỡng chuẩn của PREREG: `min_net_gain=4` (+10 pp trên 40 cặp để mức tăng đủ rõ), `max_broken=2` (hạn chế làm hỏng bài cũ), `max_protected_broken=0` và `max_critical=0` (không chấp nhận hồi quy protected hay lỗi nghiêm trọng), `max_token_increase_pct=20` (tránh nhồi context), `require_significance=false` với `alpha=0.10` (vẫn báo p-value và CI 90% để theo dõi). |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không (`used_example: false`, `edited_by_human: false` trong `results/candidate.json`). |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | fd1aad3c62c16fe4245c0eae58274a9ee91b68f847172a3d714910d8d56c58d9 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15 pp |
| Dự đoán Δtoken | 5 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 16 / 5 / 4 / 15 |
| Hồi quy protected | 0 |
| Δpass | 2,50 pp |
| McNemar exact p | 1,0000 |
| Khoảng tin cậy 90 % | -10,00 đến 15,00 pp |
| Δtoken | 10,53 % |
| Quyết định | REJECT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Đã thêm 1 câu vào `system_prompt.md` cho cụm `chunk:edge_empty` dựa trên 3 bài trượt ở dev: `dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`. Cả 3 đều qua test công khai nhưng trượt evaluator với tag `edge_empty` do bỏ sót kiểm tra đầu vào rỗng, `size <= 0` và giữ phần dư cuối. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | `REJECT` (`exit_code: 1`), vi phạm 2 ngưỡng trong `PREREG.json`: (1) Mức tăng ròng `b - c = 5 - 4 = 1 < min_net_gain (4)`; (2) Số bài bị làm hỏng `c = 4 > max_broken (2)`. Các ngưỡng khác đạt (`c_protected = 0 <= 0`, `critical = 0 <= 0`, `token_increase_pct = 10,53% <= 20%`). |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán Δpass = `+15 pp`, đo thật = `+2,50 pp` (CI 90%: `[-10,00; 15,00] pp`, `p = 1,0000`) — thấp hơn nhiều do hồi quy ở các họ khác ngoài `chunk`. Dự đoán Δtoken = `+5 %`, đo thật = `+10,53 %` (466,55 -> 515,68 token/tác vụ) — tăng nhiều hơn dự đoán do một số bài cần thêm lượt thử lại. |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | Có 9 bài đổi kết quả (`b = 5`, `c = 4`): **Cải thiện (b=5):** `val-merge-config-ab1d9cd77f` (`merge_config`), `val-normalize-name-9e8f1ddaab` (`normalize_name`), `val-paginate-2f5a39369a` (`paginate`), `val-parse-ts-8ddd7cdd5c` (`parse_ts`), `val-round-money-a9c0827bec` (`round_money`). **Hồi quy (c=4, `c_protected=0`):** `val-paginate-5fb5a41903` và `val-paginate-f342dc4d55` (`paginate`), `val-parse-ts-4d8fba89f8` (`parse_ts`), `val-round-money-8efec29567` (`round_money`). Ví dụ bài bị làm hỏng: `val-paginate-5fb5a41903` (v0 đạt, v1 trượt). |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Tập `val` chỉ có `n = 40` cặp nên khoảng tin cậy 90% rộng (`[-10,00; 15,00] pp`), dễ nhiễu khi số cặp bất đồng nhỏ (`m = 9`). Ngoài ra, nếu dùng `val` để thử nhiều ứng viên rồi chọn bản tốt nhất sẽ gây thiên lệch chọn lọc (winner's curse / overfit vào `val`). |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO** |
| Bước tiếp theo và cách kiểm chứng | Giữ `ACTIVE` ở `v0` (đã xác nhận qua `rollback-drill` và `FREEZE.json`). Trên một nhánh/workspace mới (không sửa lại trên workspace đã chạy `val` này), tinh chỉnh `lesson` hẹp hơn, sát đúng hợp đồng của `chunk` (hoặc tách thành skill riêng cho `chunk`) để tránh ảnh hưởng chéo sang `paginate`, `parse_ts`, `round_money`; sau đó khóa lại từ đầu (PREREG -> lock -> paired val -> gate). |
