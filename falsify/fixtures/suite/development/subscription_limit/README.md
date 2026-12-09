# Subscription Limit

A subscription must be active on the final valid day.

```falsify
contract subscription_limit.process_a:
  input age: int
  result bool
  ensures result == (age <= 30)
```

```falsify
contract subscription_limit.process_b:
  input age: int
  result bool
  ensures result == (age <= 30)
```
