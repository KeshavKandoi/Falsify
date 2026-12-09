def process_a(captured: int, refund: int) -> int:
    return captured - refund


def process_b(captured: int, refund: int) -> int:
    if refund <= 0:
        return captured
    return captured - refund
