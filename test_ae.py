import sys
sys.path.insert(0, 'E:/MathMind-AI')

import importlib.util
spec = importlib.util.spec_from_file_location('answer_extractor', 'E:/MathMind-AI/math_constraints/answer_extractor.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

normalize_answer = mod.normalize_answer

test_cases = [
    (r'\boxed{x = 2 \text{ (thoa ma n)}}', 'boxed with text'),
    (r'\boxed{42}', 'plain number'),
    (r'x \in {1; 2}', 'set notation with semicolon'),
    (r'S = {1, 2}', 'set declaration with comma'),
    (r'\boxed{-3}', 'negative number'),
    (r'\boxed{x_1 = 1, x_2 = 2}', 'subscripts in box'),
    (r'\boxed{x = 1 \text{ and } x = 2}', 'boxed with and'),
]

print('=' * 60)
print('TEST ANSWER EXTRACTOR')
print('=' * 60)

for raw, desc in test_cases:
    result = normalize_answer(raw)
    status = 'OK' if result['success'] else 'FAIL'
    print(f"{status} {desc:30s} -> Success: {result['success']}, Answer: {result['answer']}, Format: {result['format']}")
PYEOF