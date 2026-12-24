# Bàn giao: client gọi đối tác

- Xong: gọi lại tối đa 3 lần khi `ConnectionError`, chỉ với GET. Trước đây POST cũng bị gọi lại, đã sửa và có test.
- Xong: tham số `timeout` của `call`, mặc định 5 giây.
