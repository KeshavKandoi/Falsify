# Wallet Debit

An invalid withdrawal must preserve the balance.

A withdrawal succeeds when the amount is positive and no greater than the
available balance. On success, the new balance is the original balance minus
the withdrawn amount. A successful withdrawal may reduce the balance to zero.

```falsify
contract wallet_debit.process_a:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures amount > 0 and amount <= balance implies result == balance - amount
```

```falsify
contract wallet_debit.process_b:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures amount > 0 and amount <= balance implies result == balance - amount
```
