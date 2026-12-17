import sys
sys.path.insert(0, '/E/MathMind-AI')
from math_constraints.parser import extract_boxed_answers
import re

# Debug the second test case
test_input = r'V\\u1eady \\boxed{\\frac{3}{2}}'
print('Test input:', repr(test_input))
print('Test input chars:', [c for c in test_input])
print()

result = extract_boxed_answers(test_input)
print('Result:', result)
print('Expected: [r\"\\\\frac{3}{2}\"] i.e.', [r'\\frac{3}{2}'])

# Also test with double backslash
test_input2 = r'V\\u1eady \\\\boxed{\\\\frac{3}{2}}'
print()
print('Test input2:', repr(test_input2))
print('Test input2 chars:', [c for c in test_input2])
result2 = extract_boxed_answers(test_input2)
print('Result2:', result2)
print('Expected2: [r\"\\\\frac{3}{2}\"] i.e.', [r'\\frac{3}{2}'])

# Simple test
test_input3 = r'\\boxed{42}'
print()
print('Test input3:', repr(test_input3))
result3 = extract_boxed_answers(test_input3)
print('Result3:', result3)
print('Expected3: [\"42\"]')