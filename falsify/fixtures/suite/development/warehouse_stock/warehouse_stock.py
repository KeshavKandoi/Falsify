def process_a(stock: int, quantity: int) -> int:
    if quantity < 0 or quantity > stock:
        return stock
    return stock - quantity


def process_b(stock: int, quantity: int) -> int:
    if quantity < 0:
        return stock
    return stock - quantity
