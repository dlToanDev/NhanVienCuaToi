# Voucher

- Xong: `parse(code)`.
- Còn lại: `discount(total, code, today)` trả về số tiền giảm. Mã dùng được đến hết ngày ghi trên mã, quá ngày thì ValueError. Làm tròn xuống, tối đa 50.000.
