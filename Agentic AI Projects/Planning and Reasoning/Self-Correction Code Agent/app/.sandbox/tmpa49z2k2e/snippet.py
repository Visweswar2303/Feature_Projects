def solve(n):
    a,b=0,1
    for _ in range(n): a,b=b,a+b
    return a

print('PASS' if solve(10)==55 else 'FAIL')
print('PASS' if solve(0)==0 else 'FAIL')
print('PASS' if solve(1)==1 else 'FAIL')
