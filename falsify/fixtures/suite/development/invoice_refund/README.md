# Invoice Refund

A refund beyond the remaining captured amount must preserve the remaining amount.

```falsify
contract invoice_refund.process_a:
  input remaining: int
  input requested: int
  result int
  domain remaining >= 0
  ensures requested > remaining implies result == remaining
```

```falsify
contract invoice_refund.process_b:
  input remaining: int
  input requested: int
  result int
  domain remaining >= 0
  ensures requested > remaining implies result == remaining
```
