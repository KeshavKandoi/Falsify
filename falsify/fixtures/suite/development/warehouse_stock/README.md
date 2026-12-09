# Warehouse Stock

Inventory must stay nonnegative after reservations.

```falsify
contract warehouse_stock.process_a:
  input stock: int
  input quantity: int
  result int
  sequence stock = 3
  ensures result >= 0
```

```falsify
contract warehouse_stock.process_b:
  input stock: int
  input quantity: int
  result int
  sequence stock = 3
  ensures result >= 0
```
