import sys
sys.path.insert(0, 'E:/MathMind-AI')

import importlib.util
spec = importlib.util.spec_from_file_location('step_verifier', 'E:/MathMind-AI/math_constraints/step_verifier.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

verify_step_equivalence = mod.verify_step_equivalence
verify_solution_steps = mod.verify_solution_steps

# Test 1: Biến đổi đúng (factoring)
r1 = verify_step_equivalence('x^2 - 3x + 2 = 0', '(x-1)(x-2) = 0')
print('Test 1 (factoring):', r1)

# Test 2: Biến đổi sai (chia cho x - làm mất nghiệm x = 0)
r2 = verify_step_equivalence('x^2 = 4', 'x = 2')
print('Test 2 (chia sai):', r2)

# Test 3: Toàn bộ chuỗi bước
steps = [
    'x^2 - 3x + 2 = 0',
    '(x-1)(x-2) = 0',
    'x-1 = 0 or x-2 = 0',
    'x = 1 or x = 2'
]
r3 = verify_solution_steps(steps)
print('Test 3 (toan bo chuoi):', r3)

# Test 4: Ví dụ mất nghiệm
steps2 = [
    'x^2 = 4x',
    'x = 4',  # Lỗi: đã chia cho x, mất nghiệm x = 0
    'x = 4'   # Lỗi tiếp theo
]
r4 = verify_solution_steps(steps2)
print('Test 4 (thatnghiem):', r4)