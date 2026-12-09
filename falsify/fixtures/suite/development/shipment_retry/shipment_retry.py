def process_a(state: int, retry: bool) -> int:
    if retry and state == 0:
        return 1
    return state


def process_b(state: int, retry: bool) -> int:
    if retry:
        return state + 1
    return state
