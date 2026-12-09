# Wallet arithmetic

An invalid withdrawal leaves the wallet balance unchanged. A withdrawal
is invalid when its amount is zero, negative, or greater than the balance.

```falsify
contract wallet.withdraw:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures result >= 0
```

```falsify
contract wallet.withdraw_correct:
  input balance: int
  input amount: int
  result int
  domain balance >= 0
  ensures amount <= 0 or amount > balance implies result == balance
  ensures result >= 0
```
