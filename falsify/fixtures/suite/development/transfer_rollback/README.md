# Transfer Rollback

A rejected transfer must preserve the available funds.

```falsify
contract transfer_rollback.process_a:
  input funds: int
  input units: int
  input accepted: bool
  result int
  ensures not accepted implies result == funds
```

```falsify
contract transfer_rollback.process_b:
  input funds: int
  input units: int
  input accepted: bool
  result int
  ensures not accepted implies result == funds
```
