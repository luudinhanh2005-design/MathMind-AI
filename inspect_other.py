
import pandas as pd

df = pd.read_csv(
    "data/processed/algebra_train_classified.csv"
)

other = df[df["category"] == "other"]

print("Tổng bài other:", len(other))
print("\n30 bài toán mẫu:\n")

for i, problem in enumerate(
    other["problem_vi"].head(30), start=1
):
    print(f"{i}. {problem}\n")
