import sys
sys.path.insert(0, '/E/MathMind-AI')

import re
from math_constraints.parser import parse_equation

# Debug the stopword removal
candidate = 'Tim m de (m-1)x^2 + 2x - 1 = 0 co nghiem kep.'
viet_stopwords = {'tim', 'de', 'co', 'nghiem', 'kep', 'phuong', 'trinh', 'he', 'giai',
                  'xet', 'dang', 'thuc', 'hay', 'chung', 'minh', 'gia', 'tri', 'duoc'}

# Check Vietnamese chars
has_viet = bool(re.search(r'[àáảãạăâđêôơưÀÁẢÃẠĂÂĐÊÔƠƯ]', candidate))
print(f'Has Vietnamese chars: {has_viet}')

# After stopword removal
cleaned = re.sub(r'\b(' + '|'.join(viet_stopwords) + r')\b', '', candidate, flags=re.IGNORECASE)
print(f'Cleaned: "{cleaned}"')

# Try parse
p = parse_equation(cleaned)
print(f'Parsed: {p}')

# Also test the full extract_equations flow
from math_constraints.parser import extract_equations
eqs = extract_equations('Tim m de (m-1)x^2 + 2x - 1 = 0 co nghiem kep.')
print(f'extract_equations result: {eqs}')
"