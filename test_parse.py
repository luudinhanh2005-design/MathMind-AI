import sys
sys.path.insert(0, '/E/MathMind-AI')

# Test just parse_expression
from math_constraints.parser import parse_expression

result = parse_expression('x**2 - 3*x + 2')
print(f'parse_expression result: {result}')

# Test with ^
result2 = parse_expression('x^2 - 3x + 2')
print(f'parse_expression with ^: {result2}')