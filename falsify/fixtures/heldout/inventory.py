"""Standalone stock arithmetic fixtures."""


def reserve(stock: int, units: int) -> int:
    if units >= 0:
        return stock - units
    return stock


def reserve_correct(stock: int, units: int) -> int:
    if units < 0 or units > stock:
        return stock
    return stock - units
