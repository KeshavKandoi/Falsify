# Record Visibility

Private records must only be visible to their owner.

```falsify
contract record_visibility.process_a:
  input role: str
  input public: bool
  result bool
  ensures not public and role != "owner" implies result == False
```

```falsify
contract record_visibility.process_b:
  input role: str
  input public: bool
  result bool
  ensures not public and role != "owner" implies result == False
```
