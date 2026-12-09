# Inventory reservation

A reservation must preserve nonnegative inventory.

```falsify
contract inventory.reserve:
  input stock: int
  input units: int
  result int
  domain stock >= 0
  ensures result >= 0
```

```falsify
contract inventory.reserve_correct:
  input stock: int
  input units: int
  result int
  domain stock >= 0
  ensures result >= 0
```
