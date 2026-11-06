
import pandas as pd

from config import TRAIN_CLASSIFIED_CSV, setup_utf8

setup_utf8()
df = pd.read_csv(TRAIN_CLASSIFIED_CSV)

other = df[df["category"] == "other"]

print("Tổng bài other:", len(other))
print("\n30 bài toán mẫu:\n")

for i, problem in enumerate(
    other["problem_vi"].head(30), start=1
):
    print(f"{i}. {problem}\n")
