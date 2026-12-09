# Approval Workflow

Completion must preserve an item that has not been approved.

```falsify
contract approval_workflow.process_a:
  input phase: int
  input approve: bool
  input finish: bool
  result int
  sequence phase = 0
  ensures finish and phase == 0 implies result == phase
```

```falsify
contract approval_workflow.process_b:
  input phase: int
  input approve: bool
  input finish: bool
  result int
  sequence phase = 0
  ensures finish and phase == 0 implies result == phase
```
