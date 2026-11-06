
import pandas as pd

from config import TEST_CSV, TRAIN_CSV, setup_utf8

setup_utf8()

train = pd.read_csv(TRAIN_CSV)
test = pd.read_csv(TEST_CSV)

required = ["problem_vi", "solution_vi"]

for name, df in [("TRAIN", train), ("TEST", test)]:
    print(f"\n===== {name} =====")
    print("Số mẫu:", len(df))
    print("Thiếu dữ liệu:")
    print(df[required].isna().sum())

    print("Đề bài trùng:", df["problem_vi"].duplicated().sum())
    print("Lời giải rỗng:",
          (df["solution_vi"].astype(str).str.strip() == "").sum())

# Kiểm tra đề bài trùng giữa train và test
train_questions = set(train["problem_vi"].dropna().str.strip())
test_questions = set(test["problem_vi"].dropna().str.strip())

overlap = train_questions & test_questions

print("\n===== KIỂM TRA RÒ RỈ DỮ LIỆU =====")
print("Câu hỏi trùng giữa train và test:", len(overlap))

# Xem ngẫu nhiên 5 mẫu
print("\n===== 5 MẪU NGẪU NHIÊN =====")
for _, row in train.sample(
    min(5, len(train)), random_state=42
).iterrows():
    print("\nĐỀ:", row["problem_vi"])
    print("LỜI GIẢI:", row["solution_vi"][:500])
    print("-" * 60)
