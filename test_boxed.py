import sys
sys.path.insert(0, '/E/MathMind-AI')
import re

# Test cases
test_cases = [
    (r'\\boxed{42}', ["42"]),
    (r'V\\u1eady \\\\boxed{\\\\frac{3}{2}}', ["\\\\frac{3}{2}"]),
    (r'\\boxed{test}', ["test"]),
]

for test_input, expected in test_cases:
    print(f'Input: {repr(test_input)}')
    print(f'Expected: {expected}')
    
    # Current approach: try both patterns
    matches1 = re.findall(r'\\\\\\\\boxed\\\\{([^}]+)\\\\\\\}\', test_input)
    matches2 = re.findall(r'\\\\boxed\\\\{([^}]+)\\\\\\\}\', test_input)
    all_matches = matches1 + matches2
    seen = set()
    result = []
    for m in all_matches:
        if m not in seen:
            seen.add(m)
            result.append(m)
    
    print(f'Result: {result}')
    print(f'Pass: {result == expected}')
    print()