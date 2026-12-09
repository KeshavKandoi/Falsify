from importlib import import_module

from falsify.contracts import predicate


# Requirement 7de754b6b5be70fd at README.md:16
def test_reproduced_contract():
    function = import_module('wallet').withdraw
    inputs = {'balance': 0, 'amount': -1}
    result = function(**inputs)
    invariant = predicate('amount <= 0 or amount > balance implies result == balance', {'balance': 'int', 'amount': 'int', 'result': 'int'})
    assert invariant.evaluate({**inputs, 'result': result})
