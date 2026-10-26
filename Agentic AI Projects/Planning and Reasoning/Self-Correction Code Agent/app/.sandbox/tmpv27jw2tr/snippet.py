def solve(s):
    return s[::-1]

print('PASS' if solve('abc')=='cba' else 'FAIL')
print('PASS' if solve('')=='' else 'FAIL')
