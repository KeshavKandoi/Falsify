# Payment Capture

A duplicate capture must leave the capture count unchanged.

```falsify
contract payment_capture.process_a:
  input captures: int
  input event: str
  result int
  sequence captures = 0
  ensures captures > 0 and event == "capture" implies result == captures
```

```falsify
contract payment_capture.process_b:
  input captures: int
  input event: str
  result int
  sequence captures = 0
  ensures captures > 0 and event == "capture" implies result == captures
```
