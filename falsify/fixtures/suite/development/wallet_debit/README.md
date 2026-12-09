# Wallet Debit

An invalid withdrawal must preserve the balance.

```falsify
contract wallet_debit.process_a:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
```

```falsify
contract wallet_debit.process_b:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
```
