from falsify.execution import FIXTURES
from falsify.mutation import mutations
from falsify.repository import index, ingest


def test_mutation_does_not_write_fixture():
    root = FIXTURES / "wallet"
    sources = ingest(root)
    symbols, _ = index(sources)
    symbol = symbols["wallet.withdraw_correct"]
    variants = mutations(symbol)
    assert any(
        variant.before == "amount > balance" and variant.after == "amount >= balance"
        for variant in variants
    )
    assert all(variant.before != variant.after for variant in variants)
    assert sources == ingest(root)


def test_equivalence_distinguishes_observable_change_from_domain_equivalence():
    import time

    from falsify.contracts import compile_contract
    from falsify.equivalence import difference
    from falsify.repository import Source

    root = FIXTURES / "wallet"
    symbols, _ = index(ingest(root))
    original = symbols["wallet.withdraw_correct"]
    contract = compile_contract(
        "contract wallet.withdraw_correct:\ninput balance: int\ninput amount: int\nresult int\n"
        "domain balance >= 0\nensures result >= 0"
    )
    variants = mutations(original)
    for after, expected in [("amount < 0", "EQUIVALENT"), ("balance + amount", "DIFFERENT")]:
        variant = next(item for item in variants if item.after == after)
        symbols, _ = index([Source("wallet.py", "", variant.source)])
        status, witness = difference(
            original, symbols[original.name], [contract], time.monotonic() + 2
        )
        assert status == expected
        if witness is not None:
            assert witness["original"] != witness["mutant"]
