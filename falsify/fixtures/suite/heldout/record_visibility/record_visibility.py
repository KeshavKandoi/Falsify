def process_a(role: str, public: bool) -> bool:
    return role == "owner" or not public


def process_b(role: str, public: bool) -> bool:
    return role == "owner" or public
