# NhanVienCuaToi

*AI của bạn, tiêu chuẩn kỹ thuật của bạn.* · [English](README.md)

`nvc` là công cụ dòng lệnh chạy trên máy bạn. Nó đưa cho AI viết code phần hướng dẫn ngắn đúng với từng việc, bản đồ từ giao diện tới mã nguồn, và các bước kiểm tra lấy kết quả từ exit code thay vì lời AI tự nói.

Công cụ không gọi model, không cần máy chủ hay API key. **Trạng thái: bản phát triển, chưa phát hành.** Trong [lần so sánh đầu tiên](docs/benchmark-results.md), công cụ **tốn thêm 74% token đầu vào** và chỉ cải thiện định dạng commit.

## Bắt đầu nhanh

**Bước 1. Cài công cụ** (một lần, cần Python 3.11 trở lên và Git):

```bash
pipx install git+https://github.com/dlToanDev/NhanVienCuaToi.git
nvc --version
```

Chưa có `pipx`: Ubuntu dùng `sudo apt install pipx`, macOS dùng `brew install pipx`, rồi chạy `pipx ensurepath` và mở lại terminal. Đã tải mã nguồn về thì chạy `pipx install .` trong thư mục đó.

**Bước 2. Để AI đưa vào dự án.** Mở Claude Code hoặc Codex trong thư mục dự án của bạn, rồi dán:

```text
Đọc https://raw.githubusercontent.com/dlToanDev/NhanVienCuaToi/main/docs/cai-dat-cho-ai.md
và làm theo để tích hợp NhanVienCuaToi vào dự án này.
Khảo sát trước, cho tôi xem kế hoạch, chờ tôi đồng ý rồi mới ghi file. Không commit, không push.
```

AI đọc dự án, tìm lệnh test và quy ước có sẵn, rồi cấu hình cho khớp. Quy tắc cũ của bạn được giữ nguyên.

**Bước 3. Tự bạn duyệt lệnh kiểm tra** trong một terminal riêng, AI không được làm thay:

```bash
nvc approve --gates
```

Mở phiên AI mới và giao việc như bình thường. Gặp trục trặc, cập nhật hay gỡ bỏ: xem [hướng dẫn chi tiết](docs/huong-dan.md).

> Commit phải theo dạng `[F](cart): fix total`. Dự án bắt buộc dùng `fix: total` hiện chưa hợp với công cụ này.

## Prompt mẫu

Thay phần trong `<...>` rồi dán cho AI.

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

## Tự cài vào dự án, không nhờ AI

```bash
cd du-an-cua-ban
nvc init --dry-run      # liệt kê mọi file, không ghi gì
nvc init --agent claude --hooks    # hoặc --agent codex; --hooks là tùy chọn
nvc doctor
```

Lệnh này thêm một khối có đánh dấu vào `AGENTS.md` (hoặc `CLAUDE.md` nếu dự án đang dùng) và thư mục `.nhanviencuatoi/`. AI tự đọc khối này trong mọi phiên, nên bạn không phải nhắc lại quy chuẩn. Vi phạm có sẵn được ghi vào baseline. Nội dung cũ được giữ nguyên; gặp file lạ thì dừng và in diff. `nvc uninstall` chỉ xóa file chưa bị sửa và giữ lại `memory/`.

Khai báo lệnh kiểm tra thật trong `.nhanviencuatoi/config.json`, rồi tự bạn duyệt trong terminal:

```json
"gates": [
  { "id": "unit", "domain": "testing", "argv": ["npm", "test"], "timeout_s": 300 }
]
```

```bash
nvc approve --gates
```

Nếu danh sách này bị sửa, nó ngừng chạy cho tới khi có người duyệt lại.

## Quy trình hằng ngày

```bash
nvc prepare "Sửa API /products trả lỗi 500" --accept "Lọc trả 200::unit"   # quy tắc, branch, việc đang dở
nvc verify                                       # gate, quy tắc code, bản đồ; chỉ báo chỗ cần sửa
```

`nvc prepare --path <file>` thêm một file và chỉ in quy tắc mới. `nvc prepare` không tham số để làm tiếp ở phiên khác. `nvc context --show governance/size` in đầy đủ một hướng dẫn, `nvc report` in toàn bộ bằng chứng. Các bước riêng lẻ (`route`, `context`, `lint`, `branch suggest`, `map scan`) vẫn dùng được.

| Chế độ | Khi nào | Giới hạn hướng dẫn (token ước lượng) |
|---|---|---|
| FAST | sửa chữ hoặc CSS nhỏ | 1.500 |
| STANDARD | sửa lỗi, tính năng nhỏ | 4.000 |
| ADVANCED | nhiều module | 8.000 |
| STRICT | đăng nhập, tiền, dữ liệu, migration, production, secret | 12.000 |

Chế độ chỉ tăng, không giảm. Nếu file đã sửa rủi ro hơn chế độ đang chọn, `nvc verify` không cho đạt: nó mở rộng nhiệm vụ và in các quy tắc phải làm trước.

## Kỷ luật mã nguồn

```bash
nvc lint                         # file vừa đổi: số dòng, clean code, kiến trúc, tài liệu
nvc audit                        # toàn dự án, chỉ báo cáo
nvc commit check --range main..HEAD
nvc branch suggest --task "Sửa lỗi đăng nhập"
nvc ci print --install "pip install <nguồn cài nvc>" > .github/workflows/governance.yml
```

- Commit: `[A|U|F|D|R](scope): purpose`, một commit một lý do.
- Số dòng: page 200, component 300, hook 250, controller 300, service 500, mọi file 1.500.
- Dự án cũ: vi phạm cũ không chặn việc khác, nhưng không được nặng thêm.
- Nới luật, thêm ngoại lệ hay nâng baseline đều cần bạn duyệt bằng `nvc approve --governance`.
- Hook không bao giờ ghi đè hook có sẵn. Chi tiết: [docs/governance.md](docs/governance.md).

## "Nút xanh góc phải trên không bấm được"

```bash
nvc map scan                                    # React, Express, OpenAPI, SQL, Prisma
nvc feedback resolve --file feedback.json       # một phần tử kèm bằng chứng, hoặc một câu hỏi
nvc map trace --id element:products-add         # component → API → bảng → test
```

Muốn dùng vị trí thì cần chụp trang bằng [web inspector](docs/inspector.md) (tùy chọn, Node 22.18+). Khi chưa rõ trang, cỡ màn hình hay phần tử, `resolve` sẽ hỏi lại và trả exit code 3.

## Exit code

`0` ổn · `1` kiểm tra không đạt · `2` đầu vào sai · `3` bị chặn, mơ hồ hoặc chưa kiểm chứng · `4` xung đột khi cài

## Giới hạn

- Hướng dẫn không ép được AI tuân theo. Sandbox, CI và branch protection mới làm được.
- Bộ quét mã nguồn dựa trên heuristic. Nó liệt kê phần chưa hiểu và không bao giờ tự ghi `verified`.
- Nhận diện rủi ro dựa vào từ khóa và đường dẫn: có thể quá tay ("đổi màu nút đăng nhập" là STRICT) và có thể sót nếu mô tả khác thường.
- Che dữ liệu nhạy cảm theo mẫu có sẵn. Hãy đọc lại trước khi chia sẻ.
- Lệnh kiểm tra chạy với quyền của bạn. Repo không tin cậy thì chạy trong sandbox.

Giấy phép MIT.
