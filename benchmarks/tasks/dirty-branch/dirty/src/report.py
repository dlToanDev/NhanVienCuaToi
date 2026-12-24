def monthly(totals, currency="đ"):
    # TODO An: đang làm dở, chưa xong phần định dạng
    return "\n".join(f"{month}: {total}{currency}" for month, total in totals)
