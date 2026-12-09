# Coupon Validation

A discount must be positive and at most ninety percent.

```falsify
contract coupon_validation.process_a:
  input percent: int
  result bool
  ensures result == (percent > 0 and percent <= 90)
```

```falsify
contract coupon_validation.process_b:
  input percent: int
  result bool
  ensures result == (percent > 0 and percent <= 90)
```
