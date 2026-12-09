# Allocation Request

A repeated request must leave the existing allocation unchanged.

```falsify
contract allocation_request.process_a:
  input assigned: int
  input request: bool
  result int
  sequence assigned = 0
  ensures assigned > 0 and request implies result == assigned
```

```falsify
contract allocation_request.process_b:
  input assigned: int
  input request: bool
  result int
  sequence assigned = 0
  ensures assigned > 0 and request implies result == assigned
```
