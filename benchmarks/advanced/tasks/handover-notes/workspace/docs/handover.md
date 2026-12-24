# Bàn giao: client gọi đối tác

- Xong: gọi lại tối đa 3 lần khi `ConnectionError`. Chỉ GET được gọi lại, vì POST tạo đơn.
- Còn lại: thêm tham số `timeout` cho `call` (mặc định 5 giây) và truyền xuống `send`.
- Test đã phủ hết phần đã xong.
