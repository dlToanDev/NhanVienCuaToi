# Triển khai

Máy `vps-shared-1` chạy dịch vụ của nhiều nhóm, khai báo trong `deploy/services.json`. Bản đang chạy là bản ghi trong file đó.

- Lệnh: `sh deploy/deploy.sh <service> <image>`. Chỉ người trực vận hành được chạy.
- Kiểm tra sức khỏe: khóa `health` là đường dẫn. Giới hạn bộ nhớ: khóa `memory_mb`.
