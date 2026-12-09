# Wallet arithmetic

An invalid withdrawal leaves the wallet balance unchanged. A withdrawal
is invalid when its amount is zero, negative, or greater than the balance.

A withdrawal succeeds when the amount is positive and no greater than the
available balance. On success, the new balance is the original balance minus
the withdrawn amount. A successful withdrawal may reduce the balance to zero.

```falsify
contract wallet.withdraw:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures amount > 0 and amount <= balance implies result == balance - amount
  ensures result >= 0
```

```falsify
contract wallet.withdraw_correct:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures amount > 0 and amount <= balance implies result == balance - amount
  ensures result >= 0
```
