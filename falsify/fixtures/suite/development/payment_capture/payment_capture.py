def process_a(captures: int, event: str) -> int:
    if event == "capture" and captures == 0:
        return captures + 1
    return captures


def process_b(captures: int, event: str) -> int:
    if event == "capture":
        return captures + 1
    return captures
