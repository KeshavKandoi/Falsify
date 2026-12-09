# Refund Ledger

A nonpositive refund must preserve the captured amount.

```falsify
contract refund_ledger.process_a:
  input captured: int
  input refund: int
  result int
  domain captured >= 0
  ensures refund <= 0 implies result == captured
```

```falsify
contract refund_ledger.process_b:
  input captured: int
  input refund: int
  result int
  domain captured >= 0
  ensures refund <= 0 implies result == captured
```
