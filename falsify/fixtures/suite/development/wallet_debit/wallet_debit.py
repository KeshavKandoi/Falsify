def process_a(balance: int, amount: int) -> int:
    if amount > balance:
        return balance
    return balance - amount


def process_b(balance: int, amount: int) -> int:
    if amount <= 0 or amount > balance:
        return balance
    return balance - amount
