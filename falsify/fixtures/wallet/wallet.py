"""Standalone wallet arithmetic fixtures."""


def withdraw(balance: int, amount: int) -> int:
    if amount > balance:
        return balance
    return balance - amount


def withdraw_correct(balance: int, amount: int) -> int:
    if amount <= 0 or amount > balance:
        return balance
    return balance - amount
