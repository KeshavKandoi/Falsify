# Subscription Activation

Repeated activation must preserve an active subscription.

```falsify
contract subscription_activation.process_a:
  input state: int
  input event: str
  result int
  sequence state = 0
  ensures state == 1 and event == "activate" implies result == 1
```

```falsify
contract subscription_activation.process_b:
  input state: int
  input event: str
  result int
  sequence state = 0
  ensures state == 1 and event == "activate" implies result == 1
```
