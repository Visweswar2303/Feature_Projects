def solve(n):
    return sum(range(n + 1))

print('PASS' if solve(10) == 55 else 'FAIL')
print('PASS' if solve(1) == 1 else 'FAIL')
print('PASS' if solve(0) == 0 else 'FAIL')
