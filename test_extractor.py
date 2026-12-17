import sys
sys.path.insert(0, 'E:/MathMind-AI')

import importlib.util
spec = importlib.util.spec_from_file_location('answer_extractor', 'E:/MathMind-AI/math_constraints/answer_extractor.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

normalize_answer = mod.normalize_answer
check_answer_with_normalization = mod.check_answer_with_normalization

test_cases = [
    (r"\boxed{x = 2 \text{ (thoa mãn)}}", "Cho phuong trinh x = 2"),
    (r"\boxed{42}", "Dap an la so 42"),
    (r"x \in {1; 2}", "Nghiem x tuong dong 1 va 2"),
    (r"S = {1, 2}", "Tap hop phan biet"),
    (r"\boxed{-3}", "So am -3"),
    (r"\boxed{x_1 = 1, x_2 = 2}", "Hai nghiem phan biet"),
]

print("=" * 60)
print("TEST NGUOI DUNG CHO normalize_answer")
print("=" * 60)

for raw, question in test_cases:
    result = normalize_answer(raw)
    print(f"Input: {raw[:50]}...")
    print(f"  -> Success: {result['success']}, Answer: {result['answer']}, Format: {result['format']}")
    print()
    
print("=" * 60)
print("TEST NGUOI DUNG check_answer_with_normalization")
print("=" * 60)

for raw, question in test_cases:
    result = check_answer_with_normalization(question, raw)
    print(f"Cau hoi: {question[:30]}...")
    print(f"  -> Valid: {result['is_valid']}, Detail: {result['detail']}")
    print()
PYEOF