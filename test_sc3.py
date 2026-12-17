#!/usr/bin/env python
# -*- coding: utf-8 -*-
import os
os.environ["MATH_CONSTRAINTS_SELF_CORRECT_ATTEMPTS"] = "2"

from math_constraints.self_correction import solve_with_self_correction

# Generator that always returns wrong answer (missing -2)
def failing_generator(prompt):
    return 'Bước 1: x^2 = 4\nBước 2: x = 2\n\\boxed{2}'

result = solve_with_self_correction(
    'Giải phương trình x^2 = 4',
    generate=failing_generator,
    attempts=2,
)
print('success:', result['success'])
print('best_status:', result['best_status'])
print('best_answer:', result['best_answer'])
print('attempts_used:', result['attempts_used'])
print('history:')
for h in result['history']:
    print(f'  attempt {h["attempt"]}: status={h["status"]}, errors={h["errors"][:80] if h["errors"] else None}')
