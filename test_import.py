import sys
sys.path.insert(0, '/E/MathMind-AI')

from math_constraints.parser import (
    extract_equations, 
    _is_stopword, 
    _has_long_symbol, 
    extract_math_segments, 
    parse_equation, 
    parse_expression, 
    _strip_delimiters, 
    to_float
)

print("All imports successful!")

# Test extract_equations
tests = [
    'Tim m de (m-1)x^2 + 2x - 1 = 0 co nghiem kep.',
    'Tim m de x^2 - 2x + m = 0 co nghiem kep.',
    'x^2 - 3x + 2 = 0',
]

for t in tests:
    eqs = extract_equations(t)
    print(f'Q: {t[:50]}...')
    print(f'  Equations: {eqs}')
    print()