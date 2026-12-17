import sys
sys.path.insert(0, '/E/MathMind-AI')

# Read the file
with open('E:/MathMind-AI/math_constraints/parser.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the extract_equations function and fix it
# We need to:
# 1. Add viet_stopwords definition
# 2. Fix the stopword removal inside the for loop
# 3. Remove duplicate 'if parsed is None:'

# First, let's find the function
start_marker = 'def extract_equations(question: str) -> list[tuple[sp.Expr, sp.Expr]]:'
start_idx = content.find(start_marker)

if start_idx >= 0:
    # Find 'return equations' after this function
    end_marker = 'return equations'
    end_idx = content.find(end_marker, start_idx)
    
    if end_idx >= 0:
        # The old function content
        old_func = content[start_idx:end_idx + len(end_marker)]
        
        # Build the new function
        new_func = '''def extract_equations(question: str) -> list[tuple[sp.Expr, sp.Expr]]:
    """Trích các phương trình parse được từ đề bài (best-effort)."""

    value = question or ""
    # Truncate at = 0 or =0 to remove trailing Vietnamese text
    if "= 0" in value:
        value = value.split("= 0")[0] + "= 0"
    elif "=0" in value:
        value = value.split("=0")[0] + "=0"
    equations: list[tuple[sp.Expr, sp.Expr]] = []
    seen: set[tuple[str, str]] = set()

    # Vietnamese stopwords for removal before parsing
    viet_stopwords = {"tim", "m", "de", "co", "nghiem", "kep", "phuong", "trinh", "he", "giai",
                      "xet", "dang", "thuc", "hay", "chung", "minh", "gia", "tri", "duoc"}

    candidates: list[str] = []
    candidates.extend(extract_math_segments(value))
    # Không loại dấu chấm để giữ số thập phân ("0.5"); câu dài dính dấu câu
    # sẽ parse lỗi và bị bỏ ở bước dưới.
    candidates.extend(re.findall(r"[^,;!?\\n]{1,120}=[^,;!?\\n]{1,120}", value))

    # Dùng regex capture lấy hết đoạn có dấu =, sau đó parse_equation.
    # Regex trên có thể chứa nhiều từ tiếng Việt nhưng parse_equation sẽ xử lý.
    for candidate in candidates:
        # Bỏ ứng viên chứa bất đẳng thức hoặc chữ tiếng Việt lẫn vào.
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
            # Có dấu =: loại bỏ nếu TOÀN BỤC các token là stopwords.
            tokens = candidate.replace("=", " ").split()
            if not any(not _is_stopword(t) for t in tokens):
                continue
        # Loại bỏ stopwords tiếng Việt trước khi parse (giúp xử lý ngoặc đơn như (m-1)x²)
        cleaned = re.sub(r"\\b(" + "|".join(viet_stopwords) + r")\\b", "", candidate, flags=re.IGNORECASE)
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

        # Replace
        new_content = content[:start_idx] + new_func + content[end_idx + len(end_marker):]
        
        with open('E:/MathMind-AI/math_constraints/parser.py', 'w', encoding='utf-8') as f:
            f.write(new_content)
        
        print("Success! Fixed extract_equations function.")
    else:
        print("Could not find 'return equations'")
else:
    print("Could not find extract_equations function")