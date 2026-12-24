# Kiến trúc

`src/intent_service.py` nhận câu của khách và trả về ý định đầu tiên khớp.
Thứ tự ưu tiên: cancel, exchange, track, discount, size, refund (`src/refund_intent.py`), payment, greeting, shipping, warranty, hours, address, color, stock, invoice, account, password, gift, bulk, agent, thanks, complaint, review, goodbye.
