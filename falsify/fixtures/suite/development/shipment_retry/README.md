# Shipment Retry

Scheduling the same shipment repeatedly must preserve the assigned state.

```falsify
contract shipment_retry.process_a:
  input state: int
  input retry: bool
  result int
  sequence state = 0
  ensures state > 0 and retry implies result == state
```

```falsify
contract shipment_retry.process_b:
  input state: int
  input retry: bool
  result int
  sequence state = 0
  ensures state > 0 and retry implies result == state
```
