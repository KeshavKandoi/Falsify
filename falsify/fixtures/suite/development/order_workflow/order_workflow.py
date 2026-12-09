def process_a(state: int, action: str) -> int:
    if action == "confirm":
        return 1
    if action == "dispatch":
        return 2
    return state


def process_b(state: int, action: str) -> int:
    if action == "confirm":
        return 1
    if action == "dispatch" and state == 1:
        return 2
    return state
