import re

with open('E:/MathMind-AI/math_constraints/parser.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Vietnamese stopwords list
viet_stopwords = {'tim', 'm', 'de', 'co', 'nghiem', 'kep', 'phuong', 'trinh', 'he', 'giai',
                  'xet', 'dang', 'thuc', 'hay', 'chung', 'minh', 'gia', 'tri', 'duoc'}

# Add stopword removal function and modify extract_equations
# We'll add the stopword removal inside the candidate processing loop

# First, let's find the location of the stopword check in extract_equations
# and modify it to remove Vietnamese stopwords before parsing

# The key change: inside the for candidate in candidates loop, after the stopword check
# but before parse_equation, add code to remove Vietnamese stopwords from the candidate

# Let me just rewrite the whole extract_equations function with the fix
new_func = '''def extract_equations(question: str) -> list[tuple[sp.Expr, sp.Expr]]:
    \"\"\"Trích các phương trình parse được từ đề bài (best-effort).\"\"\"

    value = question or ""
    equations: list[tuple[sp.Expr, sp.Expr]] = []
    seen: set[tuple[str, str]] = set()

    # Vietnamese stopwords for removal before parsing
    viet_stopwords = {'tim', 'm', 'de', 'co', 'nghiem', 'kep', 'phuong', 'trinh', 'he', 'giai',
                      'xet', 'dang', 'thuc', 'hay', 'chung', 'minh', 'gia', 'tri', 'duoc'}

    # Cách 1: Dùng regex tìm pattern "= 0" hoặc "=0" (capture phần còn lại)
    # Pattern này sẽ capture \"(m-1)x^2 + 2x - 1 = 0\" và bỏ phần sau
    pattern = r"(.*)= 0"
    matches = re.findall(pattern, value)
    for m in matches:
        candidate = m[0] + "= 0"
        # Bỏ ứng viên chứa bất đẳng thức
        if any(symbol in candidate for symbol in ("<", ">", "!")):
            continue
        # Bỏ nếu toàn bộ là stopwords tiếng Việt (không có ký toán)
        tokens = candidate.replace("=", " ").split()
        math_tokens = {"+", "-", "*", "/", "^", "(", ")", "=", "0", "1", "2", "3", "m", "x"}
        has_math = any(not _is_stopword(t) and t not in math_tokens for t in tokens)
        if not has_math:
            continue
        # Loại bỏ stopwords tiếng Việt trước khi parse
        cleaned = re.sub(r'\b(' + '|'.join(viet_stopwords) + r')\b', '', candidate, flags=re.IGNORECASE)
        parsed = parse_equation(cleaned)
        if parsed is None:
            continue
        left, right = parsed
        if _has_long_symbol(left) or _has_long_symbol(right):
            continue
        key = (sp.sstr(left), sp.sstr(right))
        if key in seen:
            continue
        seen.add(key)
        equations.append(parsed)

    # Cách 2: Fallback là approach cũ (extract_math_segments + loop)
    # chỉ dùng khi cách 1 không tìm thấy gì
    if not equations:
        value = question or ""
        equations: list[tuple[sp.Expr, sp.Expr]] = []
        seen: set[tuple[str, str]] = set()
        candidates: list[str] = []
        candidates.extend(extract_math_segments(value))
        candidates.extend(re.findall(r"[^,;!?\n]{1,120}=[^,;!?\n]{1,120}", value))

        for candidate in candidates:
            # Bỏ ứng viên chứa bất đẳng thức
            if any(symbol in candidate for symbol in ("<", ">", "!")):
                continue
            if re.search(r"[àáảãạăâđêôơưÀÁẢÃẠĂÂĐÊÔƠƯ]", candidate):
                continue
            # Chỉ kiểm tra stopwords nếu candidate KHÔNG có dấu bằng ý nghĩa.
            # Nếu có dấu = thì coi là có thể là phương trình (dù có tiếng Việt kèm theo).
            if "=" not in candidate:
                if any(
                    _is_stopword(token) for token in candidate.replace("=", " ").split()
                ):
                    continue
            else:
                # Có dấu =: loại bỏ nếu TOÀN BỤC các token (loại trừ ký hiệu toán học)
                # là stopwords tiếng Việt.
                tokens = candidate.replace("=", " ").split()
                math_tokens = {"+", "-", "*", "/", "^", "(", ")", "=", "0", "1", "2", "3", "m", "x"}
                has_math = any(not _is_stopword(t) and t not in math_tokens for t in tokens)
                if not has_math:
                    continue
            # Truncate at "= 0" or "=0" to remove trailing Vietnamese text
            if "= 0" in candidate:
                candidate = candidate.split("= 0")[0] + "= 0"
            elif "=0" in candidate:
                candidate = candidate.split("=0")[0] + "=0"
            # Loại bỏ stopwords tiếng Việt trước khi parse
            cleaned = re.sub(r'\b(' + '|'.join(viet_stopwords) + r')\b', '', candidate, flags=re.IGNORECASE)
            parsed = parse_equation(cleaned)
            if parsed is None:
                continue
            left, right = parsed
            if _has_long_symbol(left) or _has_long_symbol(right):
                continue
            key = (sp.sstr(left), sp.sstr(right))
            if key in seen:
                continue
            seen.add(key)
            equations.append(parsed)
    return equations'''

# Find and replace the old extract_equations function
old_marker = 'def extract_equations(question: str) -> list[tuple[sp.Expr, sp.Expr]]:'
start_idx = content.find(old_marker)
if start_idx >= 0:
    # Find the end of the function
    # Look for the next top-level def or the end
    search_from = start_idx + len(old_marker)
    # Simple approach: find the next function definition at indentation level 1
    lines = content[start_idx:].split('\n')
    indent_level = None
    end_idx = len(content)
    for i, line in enumerate(lines[start_idx:], start_idx):
        # Check if this is a function definition at the top level
        stripped = line.lstrip()
        if stripped.startswith('def '):
            end_idx = content.index('\\n', content.index(line)) if '\\n' in content[start_idx:] else len(content)
            break
    
    new_content = content[:start_idx] + new_func + content[end_idx:]
    with open('E:/MathMind-AI/math_constraints/parser.py', 'w', encoding='utf-8') as f:
        f.write(new_content)
    print('Replacement successful')
else:
    print('old_marker not found')