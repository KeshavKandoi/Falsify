import json
from dataclasses import asdict

import pytest
import z3

from falsify.contracts import compile_contract, predicate


def test_compilation_preserves_invalid_inputs_and_provenance():
    contract = compile_contract(
        "contract wallet.withdraw:\ninput amount: int\nresult int\n"
        "ensures amount <= 0 implies result == 0",
        start_line=10,
    )
    assert not contract.domain
    clause = contract.ensures[0]
    assert clause.line == 13
    assert not clause.expression.evaluate({"amount": -1, "result": 1})
    assert clause.expression.evaluate({"amount": 1, "result": 1})
    assert json.loads(json.dumps(asdict(contract)))["ensures"][0]["id"] == clause.id


@pytest.mark.parametrize(
    "raw",
    [
        "__import__('os').system('true')",
        "result.__class__ == 0",
        "result[0] == 0",
        "[item for item in result] == 0",
        "result + True == 0",
        "latent_name == 0",
        "1 implies result > 0",
        "result ** 5 > 0",
        "result * result > 100",
        "(result := 5) == 5",
    ],
)
def test_rejects_unsafe_or_unsupported_constructs(raw):
    with pytest.raises(ValueError):
        predicate(raw, {"result": "int"})


def test_string_and_boolean_types_work_in_both_interpreters():
    expr = predicate("result == 'implies' and not denied", {"result": "str", "denied": "bool"})
    assert expr.evaluate({"result": "implies", "denied": False})
    solver = z3.Solver()
    solver.add(expr.evaluate({"result": z3.String("result"), "denied": z3.Bool("denied")}, True))
    assert solver.check() == z3.sat
    assert solver.model().eval(z3.String("result")).as_string() == "implies"


def test_z3_does_not_interpret_literal_python_backslashes():
    from falsify.model import concrete_value

    literal = r"\u{41}"
    expr = predicate(f"result == {literal!r}", {"result": "str"})
    value = z3.String("result")
    solver = z3.Solver()
    solver.add(expr.evaluate({"result": value}, True))
    assert solver.check() == z3.sat
    observed = concrete_value(solver.model().eval(value), "str")
    assert observed == literal
    assert not expr.evaluate({"result": "A"})
