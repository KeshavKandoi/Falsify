def process_a(divisor: int) -> bool:
    return True


def process_b(divisor: int) -> bool:
    if divisor == 0:
        raise ValueError("zero divisor")
    return True
