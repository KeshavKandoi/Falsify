# Invoice Guard

A zero divisor must be rejected by raising an exception.

```falsify
contract invoice_guard.process_a:
  input divisor: int
  result bool
  raises ValueError when divisor == 0
```

```falsify
contract invoice_guard.process_b:
  input divisor: int
  result bool
  raises ValueError when divisor == 0
```
