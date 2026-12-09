def process_a(remaining: int, requested: int) -> int:
    if requested <= 0:
        return remaining
    return remaining - requested


def process_b(remaining: int, requested: int) -> int:
    if requested <= 0 or requested > remaining:
        return remaining
    return remaining - requested
