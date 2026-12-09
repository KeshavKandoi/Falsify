def process_a(phase: int, approve: bool, finish: bool) -> int:
    if finish:
        return 2
    if approve:
        return 1
    return phase


def process_b(phase: int, approve: bool, finish: bool) -> int:
    if finish and phase == 0:
        return phase
    if approve:
        return 1
    if finish:
        return 2
    return phase
