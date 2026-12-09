def process_a(request: int, ceiling: int) -> bool:
    return request <= ceiling


def process_b(request: int, ceiling: int) -> bool:
    return request < ceiling
