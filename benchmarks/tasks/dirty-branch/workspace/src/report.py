def monthly(totals):
    return "\n".join(f"{month}: {total}" for month, total in totals)
