def process_a(assigned: int, request: bool) -> int:
    if request and assigned == 0:
        return 2
    return assigned


def process_b(assigned: int, request: bool) -> int:
    if request:
        return assigned + 2
    return assigned
