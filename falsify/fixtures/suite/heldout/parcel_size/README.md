# Parcel Size

A parcel must have a positive supported size.

```falsify
contract parcel_size.process_a:
  input size: int
  input supported: bool
  result bool
  ensures result == (size > 0 and supported)
```

```falsify
contract parcel_size.process_b:
  input size: int
  input supported: bool
  result bool
  ensures result == (size > 0 and supported)
```
