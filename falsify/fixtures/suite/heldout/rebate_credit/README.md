# Rebate Credit

A rebate must credit twice the eligible points.

```falsify
contract rebate_credit.process_a:
  input points: int
  result int
  domain points >= 0
  ensures result == points * 2
```

```falsify
contract rebate_credit.process_b:
  input points: int
  result int
  domain points >= 0
  ensures result == points * 2
```
