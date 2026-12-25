# Hướng dẫn cài đặt và sử dụng

Dành cho người mới tải về. Muốn AI tự cài và chỉnh cho hợp dự án: làm [bước 1](#1-cài-nvc), rồi dùng [prompt cài đặt](#2-để-ai-đưa-vào-dự-án).

`nvc` cho AI viết code (Claude Code, Codex) biết quy tắc cần theo trong từng việc, và chạy kiểm tra thật trước khi AI báo xong. Nó không gọi model và không cần API key. Đây là bản phát triển: hãy thử trên một branch riêng, và biết rằng nó [làm tốn thêm token](benchmark-results.md).

## 1. Cài `nvc`

Cần Python 3.11 trở lên và Git. Cài một lần, dùng cho mọi dự án:

```bash
pipx install git+https://github.com/dlToanDev/NhanVienCuaTOi.git
nvc --version
```

- Chưa có `pipx`: Ubuntu dùng `sudo apt install pipx`, macOS dùng `brew install pipx`. Sau đó chạy `pipx ensurepath` và mở lại terminal.
- Đã clone hoặc tải ZIP: mở terminal trong thư mục đó, chạy `pipx install .`
- Mới chạy thử trên Linux. macOS và Windows chưa được kiểm chứng.

Không cần chép mã nguồn của công cụ vào dự án của bạn. Lệnh `nvc init` ở bước sau tự thêm những file cần thiết.

## 2. Để AI đưa vào dự án

Mở Claude Code hoặc Codex **trong thư mục dự án của bạn**, rồi dán:

```text
Đọc https://raw.githubusercontent.com/dlToanDev/NhanVienCuaTOi/main/docs/cai-dat-cho-ai.md
và làm theo để tích hợp NhanVienCuaToi vào dự án này.
Khảo sát trước, cho tôi xem kế hoạch, chờ tôi đồng ý rồi mới ghi file. Không commit, không push.
```

Nếu AI không đọc được link, thay link bằng đường dẫn tới `docs/cai-dat-cho-ai.md` trong thư mục bạn đã tải.

AI sẽ tìm lệnh test, quy ước và phần nhạy cảm của dự án, rồi điền cấu hình. Quy tắc bạn đã viết trong `AGENTS.md` hoặc `CLAUDE.md` được giữ nguyên. Khi quy tắc cũ và mới mâu thuẫn, AI phải hỏi bạn.

**Việc bạn phải tự làm:** xem lại danh sách lệnh kiểm tra, rồi mở terminal riêng trong dự án và chạy:

```bash
nvc approve --gates      # đọc danh sách, gõ yes
```

AI không được duyệt thay bạn. Xong bước này, commit `AGENTS.md` (hoặc `CLAUDE.md`) cùng `.nhanviencuatoi/` để cả nhóm dùng chung. Mỗi người trong nhóm tự cài `nvc` và tự duyệt trên máy mình.

<details>
<summary>Tự cài bằng tay, không nhờ AI</summary>

```bash
cd du-an-cua-ban
nvc init --agent claude --dry-run    # xem trước; Codex thì dùng --agent codex
nvc init --agent claude
```

1. Điền `.nhanviencuatoi/context/project.md`: dự án làm gì, cách chạy, lệnh test, chỗ không được đụng. Không ghi mật khẩu hay token.
2. Khai báo lệnh kiểm tra trong `.nhanviencuatoi/config.json`:

   ```json
   "gates": [
     { "id": "unit", "domain": "testing", "argv": ["npm", "test"], "timeout_s": 300 }
   ]
   ```

   `argv` là lệnh tách thành từng từ. Python có thể dùng `["pytest"]`, Go dùng `["go", "test", "./..."]`. Hãy chọn lệnh tự kết thúc, không chọn chế độ watch.
3. Chạy `nvc approve --gates`, rồi `nvc doctor`. Mọi dòng nên là `ok`.
4. Tùy chọn: `nvc map scan` tạo bản đồ giao diện → API → bảng dữ liệu cho React, Express, OpenAPI, SQL và Prisma.

</details>

## 3. Dùng hằng ngày

Mở phiên AI mới và giao việc như bình thường. AI đọc quy tắc trong `AGENTS.md` hoặc `CLAUDE.md`, tự chạy `nvc prepare` khi bắt đầu và `nvc verify` khi xong. Nếu nó quên, nhắc: `Chạy nvc prepare trước khi sửa`.

Yêu cầu tốt gồm ba ý: **muốn gì, ở đâu, thế nào là xong**. Thay phần trong `<...>` rồi dán:

**Sửa lỗi**

```text
Sửa lỗi: <đang bị gì>. Cách tái hiện: <các bước>. Đúng ra phải: <kết quả mong muốn>.
Tìm nguyên nhân gốc, viết test thất bại trước rồi mới sửa. Chạy nvc verify và cho tôi xem kết quả.
```

**Thêm tính năng**

```text
Thêm tính năng: <mô tả>. Người dùng: <ai>. Xong khi: <điều kiện 1>, <điều kiện 2>.
Đưa kế hoạch ngắn và chờ tôi đồng ý trước khi viết code. Xong thì chạy nvc verify.
```

**Sửa giao diện**

```text
Ở trang <đường dẫn>, phần <chữ trên nút hoặc vị trí>: <muốn đổi gì>.
Nếu không chắc đó là phần tử nào thì hỏi tôi, đừng đoán. Kiểm tra cả điện thoại lẫn máy tính.
```

**Tìm hiểu code, không sửa**

```text
Giải thích <tính năng> chạy thế nào, từ giao diện đến dữ liệu. Ghi rõ file và dòng.
Chỗ nào chưa chắc thì nói là chưa chắc. Không sửa file.
```

**Review trước khi commit**

```text
Review các thay đổi chưa commit: lỗi logic, bảo mật, trường hợp thiếu test.
Xếp theo mức nghiêm trọng, kèm file và dòng. Chưa sửa gì.
```

**Làm tiếp việc dở ở phiên mới**

```text
Chạy nvc prepare không tham số để xem việc đang dở, tóm tắt cho tôi rồi làm tiếp.
```

## 4. Đọc kết quả

| `nvc verify` báo | Nghĩa là | Bạn làm gì |
|---|---|---|
| `PASSED` | các kiểm tra đã khai báo đều đạt | xem lại diff rồi commit |
| `FAILED` | có kiểm tra không đạt | bảo AI sửa đúng chỗ được nêu |
| `BLOCKED` | chưa kiểm tra được | đọc lý do; thường là thiếu gate hoặc cần bạn duyệt bằng lệnh được in ra |
| `UNVERIFIED` | chưa đủ bằng chứng | bổ sung kiểm tra, hoặc tự kiểm tra bằng tay |

Việc rủi ro cao (đăng nhập, tiền, dữ liệu, production) chạy ở chế độ STRICT: có thể cần thêm gate `security`, và cần bạn duyệt nhiệm vụ trước. Lệnh duyệt được in sẵn, bạn tự chạy trong terminal.

Muốn xem báo cáo đầy đủ bằng tiếng Việt, chạy `nvc report`. `PASSED` chỉ nói về những gì được kiểm tra, không thay cho việc bạn đọc lại code.

## 5. Khi gặp trục trặc

| Hiện tượng | Cách xử lý |
|---|---|
| `nvc: command not found` | `pipx ensurepath`, rồi mở lại terminal |
| `no gates configured`, `no testing gate is configured` | khai báo `gates`, xem phần tự cài ở bước 2 |
| `gate commands are new or changed` | xem lại danh sách, tự chạy `nvc approve --gates` |
| `no task here` | chạy `nvc prepare "<yêu cầu>"` trước |
| AI không theo quy tắc | chạy `nvc doctor`, rồi mở phiên AI mới |
| `init` dừng vì xung đột (exit code 4) | đọc diff được in ra; công cụ không ghi đè file lạ |
| File cũ quá dài | không chặn việc khác, nhưng file đó không được dài thêm |

## 6. Tùy chọn, cập nhật, gỡ bỏ

**Hook git:** `nvc hooks install` kiểm tra mỗi lần commit và push. Gỡ bằng `nvc hooks uninstall`.

**Quy ước commit:** `nvc` chỉ nhận dạng `[F](cart): fix total`, không nhận `fix: total`, và chưa có cấu hình để đổi. Không cài hook thì vẫn commit được, nhưng `nvc verify` sẽ báo `FAILED` khi nhiệm vụ có commit kiểu khác. Dự án bắt buộc dùng quy ước khác thì hiện chưa hợp với công cụ này.

**Cập nhật:**

```bash
pipx install --force git+https://github.com/dlToanDev/NhanVienCuaTOi.git
nvc update --dry-run && nvc update     # chạy trong từng dự án
```

**Gỡ khỏi dự án:**

```bash
nvc hooks uninstall      # nếu đã cài hook
nvc uninstall --dry-run && nvc uninstall
```

File bạn đã sửa và `memory/` được giữ lại. Gỡ hẳn công cụ: `pipx uninstall nhanviencuatoi`.

Tìm hiểu thêm: [luật và cách chỉnh](governance.md) · [chỉ vào phần tử trên trang web](inspector.md) · [mức tương thích](compatibility.md) · [giới hạn an toàn](threat-model.md)
