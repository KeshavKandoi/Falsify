def process_a(state: int, event: str) -> int:
    if event == "activate":
        return 1
    return state


def process_b(state: int, event: str) -> int:
    if event == "activate":
        return state + 1
    return state
