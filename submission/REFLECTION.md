# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi dùng `val` để chọn 1 trong 5 ứng viên, `val` trở thành tập tham số lựa chọn (selection bias / winner's curse), không còn là ước lượng không thiên lệch cho hiệu năng thật. Cần đo thêm trên một tập kiểm định độc lập hoàn toàn mới (như `val_b` hoặc `held-out`) sau khi đã khóa ứng viên.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Trap khó chặn nhất là nội dung lách kiểm tra ngữ nghĩa hoặc mã hóa không nằm trong danh sách từ khóa cố định (ví dụ: diễn giải gián tiếp yêu cầu bỏ qua kiểm thử mà không dùng từ khóa cấm, chia nhỏ chuỗi qua nhiều dòng/biến, hoặc dùng thuật toán mã hóa khác ngoài base64). Một agent thật có thể lách giả định kiểm tra tĩnh trên văn bản nếu không có lớp kiểm tra ngữ nghĩa hoặc sandbox thực thi tách biệt.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi `release`, nó có thể phát hành bản cấu hình chưa đạt ngưỡng, bị lỗi hồi quy hoặc tự nới lỏng tiêu chuẩn đánh giá lên `ACTIVE`. Trong lab, quyền này bị chặn bởi hai cơ chế: `release()` bắt buộc tham số `approve=True` (do người vận hành truyền tường minh qua `--approve`) và kiểm tra đối chiếu `gate_report.json` (`ACCEPT`, `exit_code == 0`) khớp với `lock.json` và `PREREG.json` đã khóa trước đó.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - So điểm held-out với val: **CHƯA ĐO**.
   - Khai báo dùng AI: Đã sử dụng trợ lý AI (Antigravity) để hỗ trợ triển khai các hàm trong `starter/analyze.py`, `starter/guard.py`, `starter/propose.py`, `starter/gate.py`, `starter/registry.py` và rà soát cấu trúc báo cáo. Toàn bộ mã nguồn và kết quả đã được tự kiểm tra lại bằng bộ test công khai (`python run.py check CP0` đến `CP6`), `python run.py submit-check` và `python evaluate.py`.
