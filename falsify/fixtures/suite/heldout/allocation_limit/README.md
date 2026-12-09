# Allocation Limit

Capacity at the exact ceiling must be accepted.

```falsify
contract allocation_limit.process_a:
  input request: int
  input ceiling: int
  result bool
  ensures result == (request <= ceiling)
```

```falsify
contract allocation_limit.process_b:
  input request: int
  input ceiling: int
  result bool
  ensures result == (request <= ceiling)
```
