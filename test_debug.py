import sys
sys.path.insert(0, '/E/MathMind-AI')

from math_constraints.parser import extract_equations, _is_stopword, _has_long_symbol, extract_math_segments

# Test extract_math_segments
segs = extract_math_segments('Tim m de (m-1)x^2 + 2x - 1 = 0 co nghiem kep.')
print(f'Math segments: {segs}')

# Test the regex candidates
import re
candidates = re.findall(r'[^,;!\\n]{1,120}=[^,;!\\n]{1,120}', 'Tim m de (m-1)x^2 + 2x - 1 = 0 co nghiem kep.')
print(f'Candidates: {candidates}')

# Test _is_stopword
print(f'_is_stopword("de"): {_is_stopword("de")}')
print(f'_is_stopword("m"): {_is_stopword("m")}')

# Test the full flow manually
viet_stopwords = {'tim', 'm', 'de', 'co', 'nghiem', 'kep', 'phuong', 'trinh', 'he', 'giai',
                  'xet', 'dang', 'thuc', 'hay', 'chung', 'minh', 'gia', 'tri', 'duoc'}
candidate = 'Tim m de (m-1)x^2 + 2x - 1 = 0 co nghiem kep.'
# Check Vietnamese characters
has_viet = bool(re.search(r'[àáảãạăâđêôơưÀÁẢÃẠĂÂĐÊÔƠƯ]', candidate))
print(f'Has Vietnamese chars: {has_viet}')

# After stopword removal
cleaned = re.sub(r'\b(' + '|'.join(viet_stopwords) + r')\b', '', candidate, flags=re.IGNORECASE)
print(f'Cleaned: {cleaned}')

# Try parse_equation on cleaned
from math_constraints.parser import parse_equation
p = parse_equation(cleaned)
print(f'Parse result: {p}')

# Also test simple case
print()
print('--- Test simple case ---')
candidate2 = 'x^2 - 2x + m = 0'
cleaned2 = re.sub(r'\b(' + '|'.join(viet_stopwords) + r')\b', '', candidate2, flags=re.IGNORECASE)
print(f'Cleaned2: {cleaned2}')
p2 = parse_equation(cleaned2)
print(f'Parse result2: {p2}')