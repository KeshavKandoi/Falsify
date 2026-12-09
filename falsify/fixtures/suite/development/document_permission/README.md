# Document Permission

Only a document editor may publish a change.

```falsify
contract document_permission.process_a:
  input editor: bool
  input publish: bool
  result bool
  ensures result == (editor and publish)
```

```falsify
contract document_permission.process_b:
  input editor: bool
  input publish: bool
  result bool
  ensures result == (editor and publish)
```
