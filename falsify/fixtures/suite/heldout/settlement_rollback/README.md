# Settlement Rollback

A failed settlement must leave the prior ledger value intact.

```falsify
contract settlement_rollback.process_a:
  input ledger: int
  input delta: int
  input failed: bool
  result int
  sequence ledger = 0
  ensures failed implies result == ledger
```

```falsify
contract settlement_rollback.process_b:
  input ledger: int
  input delta: int
  input failed: bool
  result int
  sequence ledger = 0
  ensures failed implies result == ledger
```
