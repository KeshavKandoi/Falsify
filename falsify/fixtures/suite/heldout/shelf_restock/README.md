# Shelf Restock

A restock with negative quantity must preserve the inventory count.

```falsify
contract shelf_restock.process_a:
  input count: int
  input quantity: int
  result int
  sequence count = 0
  ensures quantity < 0 implies result == count
```

```falsify
contract shelf_restock.process_b:
  input count: int
  input quantity: int
  result int
  sequence count = 0
  ensures quantity < 0 implies result == count
```
