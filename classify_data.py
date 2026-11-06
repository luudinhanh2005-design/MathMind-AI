
import pandas as pd
import re
from pathlib import Path

INPUT_FILE = Path("data/processed/algebra_train.csv")
OUTPUT_FILE = Path("data/processed/algebra_train_classified.csv")


def classify_problem(problem):
    text = str(problem).lower()

    # 1. Hệ phương trình
    if re.search(r"\b(system of equations|solve the system|simultaneous equations)\b", text):
        return "linear_system"

    # 2. Bất phương trình
    if re.search(r"\b(inequality|inequalities|greater than|less than)\b", text):
        return "inequality"

    # 3. Dãy số
    if re.search(r"\b(sequence|arithmetic sequence|geometric sequence|consecutive terms)\b", text):
        return "sequence"

    # 4. Hàm số
    if re.search(r"\b(function|domain|range|f\(x\)|inverse function|composition)\b", text):
        return "function"

    # 5. Bài toán số nguyên
    if re.search(r"\b(integer|integers|consecutive even|consecutive odd|positive integers)\b", text):
        return "integer_problem"

    # 6. Lũy thừa và căn thức
    if re.search(r"\b(exponent|power|radical|square root|cube root)\b", text):
        return "exponent_radical"

    # 7. Hình học
    if re.search(r"\b(circle|parabola|triangle|rectangle|square|radius|diameter|area|perimeter)\b", text):
        return "geometry"

    # 8. Đa thức
    if re.search(r"\b(polynomial|coefficient|factorization|factorise|factorize)\b", text):
        return "polynomial"

    # 9. Phương trình bậc hai
    if re.search(r"\b(quadratic equation|roots of|solutions of)\b", text):
        return "quadratic"

    # 10. Phương trình tổng quát
    if re.search(r"\b(equation|solve for|find all values of)\b", text):
        return "equation"

    # 11. Biểu thức
    if re.search(r"\b(simplify|evaluate|expression|value of)\b", text):
        return "expression"

    # 12. Bài toán thực tế
    if re.search(r"\b(age|money|price|cost|speed|distance|hours|workers|percent|percentage)\b", text):
        return "word_problem"

    return "other"


def main():
    df = pd.read_csv(INPUT_FILE)

    # Phân loại bằng đề bài tiếng Anh
    df["category"] = df["problem"].apply(classify_problem)

    print("=== SỐ LƯỢNG THEO NHÓM ===")
    print(df["category"].value_counts())

    print("\n=== TỶ LỆ PHẦN TRĂM ===")
    print((df["category"].value_counts(normalize=True) * 100).round(2))

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print(f"\nĐã lưu: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
