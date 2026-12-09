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
