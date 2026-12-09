def process_a(ledger: int, delta: int, failed: bool) -> int:
    return ledger + delta


def process_b(ledger: int, delta: int, failed: bool) -> int:
    if failed:
        return ledger
    return ledger + delta
