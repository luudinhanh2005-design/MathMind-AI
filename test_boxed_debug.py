import sys
sys.path.insert(0, '/E/MathMind-AI')

from math_constraints.parser import extract_boxed_answers, _find_closing_brace
import re

# Test case 1: simple boxed
s1 = r'\\boxed{42}'
print('Test 1:')
print('  Input:', repr(s1))
print('  Result:', extract_boxed_answers(s1))
print('  Expected: ["42"]')
print()

# Test case 2: nested braces
s2 = r'V\\u1eady \\\\boxed{\\\\frac{3}{2}}'
print('Test 2:')
print('  Input:', repr(s2))
print('  Result:', extract_boxed_answers(s2))
print('  Expected: ["\\\\frac{3}{2}"] i.e. string with 2 backslashes + frac{3}{2}')
print()

# Debug test 2
print('Debug Test 2:')
idx = s2.find('\\\\\\\\boxed{')
print('  find idx:', idx)
if idx >= 0:
    brace_start = idx + 8
    print('  brace_start:', brace_start, 'char:', repr(s2[brace_start:brace_start+10]) if brace_start < len(s2) else 'N/A')
    close_idx = _find_closing_brace(s2, brace_start)
    print('  close_idx:', close_idx)
    if close_idx >= 0:
        content = s2[brace_start+1:close_idx]
        print('  content:', repr(content))
        print('  content chars:', [c for c in content])