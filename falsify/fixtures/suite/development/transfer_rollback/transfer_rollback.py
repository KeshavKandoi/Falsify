def process_a(funds: int, units: int, accepted: bool) -> int:
    return funds - units


def process_b(funds: int, units: int, accepted: bool) -> int:
    if accepted:
        return funds - units
    return funds
