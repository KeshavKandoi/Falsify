# Order Workflow

An order must enter dispatch only after confirmation.

```falsify
contract order_workflow.process_a:
  input state: int
  input action: str
  result int
  sequence state = 0
  ensures action == "dispatch" and state != 1 implies result == state
```

```falsify
contract order_workflow.process_b:
  input state: int
  input action: str
  result int
  sequence state = 0
  ensures action == "dispatch" and state != 1 implies result == state
```
