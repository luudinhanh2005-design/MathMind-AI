import sys
sys.path.insert(0, '/E/MathMind-AI')
from math_constraints.parser import extract_equations

tests = [
    'Tim m de phuong trinh x^2 - 2x + m = 0 co nghiem kep.',
    'Tim m de x^2 - 2mx + 3 = 0',
    'x^2 - 3x + 2 = 0',
    '(m-1)x^2 + 2x - 1 = 0 co nghiem.',
]

for t in tests:
    eqs = extract_equations(t)
    print(f'Q: {t[:50]}...')
    print(f'  Equations: {eqs}')
    print()