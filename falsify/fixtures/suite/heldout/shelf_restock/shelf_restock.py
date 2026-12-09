def process_a(count: int, quantity: int) -> int:
    if quantity < 0:
        return count
    return count + quantity


def process_b(count: int, quantity: int) -> int:
    return count + quantity
