# Tích hợp NhanVienCuaToi vào một dự án (dành cho AI)

Người dùng nhờ bạn đọc file này để đưa `nvc` vào dự án đang mở. Mục tiêu: cấu hình phản ánh đúng dự án này, không phải bản mặc định. Hướng dẫn cho người: [huong-dan.md](huong-dan.md).

## Giới hạn

- Trước khi người dùng đồng ý với kế hoạch ở bước 2: chỉ đọc, không ghi file, không cài gì.
- Không chạy `nvc approve`, không đặt `NVC_APPROVED_GATES` hay `NVC_APPROVED_GOVERNANCE`, không sửa thư mục lưu phê duyệt. Đó là quyền của người dùng.
- Không commit, push, cài hook hay thêm CI nếu người dùng chưa yêu cầu.
- Không sửa code của dự án để kiểm tra đạt. Không đọc hay chép secret; với `.env` chỉ cần biết là có file.
- Không bịa lệnh hay quy ước. Không tìm thấy thì ghi "chưa rõ" và hỏi.

## 1. Khảo sát

1. Chạy `nvc --version`. Nếu chưa có, đưa lệnh này vào kế hoạch: `pipx install git+https://github.com/dlToanDev/NhanVienCuaTOi.git` (cần Python 3.11+).
2. Chạy `git status --short`. Có thay đổi chưa commit thì báo người dùng và không đụng vào chúng.
3. Nếu đã có `.nhanviencuatoi/`, đừng cài lại: chạy `nvc doctor`, rồi chỉ bổ sung phần thiếu.
4. Đọc `AGENTS.md`, `CLAUDE.md`, README, tài liệu đóng góp, file khai báo gói (`package.json`, `pyproject.toml`, `go.mod`...), cấu hình CI và `git log --oneline -20`.
5. Xác định:
   - dự án làm gì, chạy trên máy thế nào;
   - lệnh test, lint, kiểm tra kiểu, build **có thật**, ưu tiên lệnh CI đang dùng;
   - quy ước commit, branch, cấu trúc thư mục;
   - phần nhạy cảm: đăng nhập, tiền, migration, production, code tự sinh.

## 2. Kế hoạch, rồi dừng lại chờ

Chạy `nvc init --agent <claude|codex> --dry-run` nếu đã có `nvc`; chọn đúng agent bạn đang là. Rồi trình bày ngắn gọn:

- file sẽ được tạo hoặc sửa;
- từng gate: lệnh, lấy từ file nào, có cần database, mạng hay dịch vụ ngoài không;
- nội dung dự định ghi vào `context/project.md`;
- **mâu thuẫn** giữa quy tắc của dự án và của `nvc`, kèm đề xuất. Hay gặp:
  - Commit: `nvc` dùng `[A|U|F|D|R](scope): purpose` và không có cấu hình để đổi. Commit mới sai dạng làm `nvc verify` báo `FAILED`, kể cả khi không cài hook. Dự án dùng kiểu khác thì hỏi người dùng có chấp nhận đổi không; nếu không, khuyên họ chưa nên cài.
  - Số dòng: giới hạn chỉnh được bằng `limits` trong `governance.json`.
  - Branch: loại branch chỉnh được bằng `branches.types`.
- câu hỏi còn lại, chỉ hỏi điều làm thay đổi cấu hình.

Kết thúc bằng câu hỏi xin đồng ý. **Chưa được đồng ý thì không làm bước 3.**

## 3. Cài và cấu hình

1. Chạy `nvc init --agent <claude|codex>`. Exit code 4 là xung đột: đưa diff cho người dùng, không tự ghi đè.
2. Điền `.nhanviencuatoi/context/project.md`, tối đa 12 dòng nội dung; phần dư không được in ra. Nội dung này được in ra ở mỗi nhiệm vụ nên từng dòng đều tốn token. Giữ các mục có sẵn; ghi điều riêng của dự án, không lặp lại quy tắc chung.
3. Thêm gate vào `.nhanviencuatoi/config.json`, giữ nguyên các khóa khác:

   ```json
   "gates": [
     { "id": "unit", "domain": "testing", "argv": ["npm", "test"], "timeout_s": 300 }
   ]
   ```

   - `id`: chữ thường, số, `-`, `_`; không dùng `governance`.
   - `domain`: `requirement`, `architecture`, `frontend`, `backend`, `database`, `ai`, `security`, `testing`, `performance`, `release` hoặc `docs`.
   - Nên có ít nhất một gate `testing`: thiếu nó thì mọi nhiệm vụ lớn hơn FAST đều `BLOCKED`. Nhiệm vụ STRICT về bảo mật cần thêm gate `security`. Dự án chưa có lệnh phù hợp thì nói rõ, không dựng lệnh giả.
   - `argv`: mỗi từ một phần tử. Không dùng `&&`, `|` hay chế độ watch. Lệnh trong thư mục con thì thêm `"cwd": "packages/web"`.
   - Không khai báo lệnh deploy, publish, xóa dữ liệu, chạy migration trên database thật hoặc tốn tiền.
4. Chỉ sửa `.nhanviencuatoi/governance.json` khi khảo sát cho thấy cần. `kinds` gán loại cho thư mục đặt tên khác thường; `exclude` dành cho code tự sinh và phải có `reason`. Không nới giới hạn để che file quá dài: vi phạm cũ đã nằm trong baseline.
5. Không sửa nội dung giữa `nhanviencuatoi:begin` và `nhanviencuatoi:end`, và không sửa `.nhanviencuatoi/pack/`; sửa ở đó làm hỏng việc cập nhật. Quy tắc riêng của dự án đặt ngoài khối này.
6. Dự án dùng React, Express, OpenAPI, SQL hoặc Prisma thì chạy `nvc map scan`.

## 4. Kiểm tra

1. Tự chạy từng lệnh gate một lần. Lệnh vốn đã lỗi thì báo nguyên lỗi, không bỏ gate và không sửa code cho qua.
2. Chạy `nvc doctor` và `nvc audit`.
3. Chạy `git status --short`, xác nhận chỉ có file trong kế hoạch thay đổi.

## 5. Báo cáo

Nêu: file đã đổi, kết quả thật của từng lệnh, điều chưa kiểm tra được, mâu thuẫn còn lại. Rồi nhắc người dùng hai việc:

1. Xem lại `gates`, mở terminal riêng trong dự án, tự chạy `nvc approve --gates`. Trước đó `nvc verify` sẽ báo `BLOCKED`, và như vậy là đúng.
2. Mở phiên AI mới để quy tắc được nạp, rồi giao việc như bình thường.
