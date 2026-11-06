    
from datasets import load_dataset
import pandas as pd
from pathlib import Path

# Tai subset Algebra
dataset = load_dataset(
    "ura-hcmut/Vietnamese-MATH",
    "algebra"
)

# Chuyen thanh DataFrame
train_df = dataset["train"].to_pandas()
test_df = dataset["test"].to_pandas()

# Kiem tra du lieu thieu
print("Train ban dau:", len(train_df))
print("Test ban dau:", len(test_df))

print("\nDu lieu thieu trong train:")
print(train_df[["problem_vi", "solution_vi"]].isna().sum())

# Loai mau thieu de bai hoac loi giai
train_df = train_df.dropna(
    subset=["problem_vi", "solution_vi"]
)
test_df = test_df.dropna(
    subset=["problem_vi", "solution_vi"]
)

# Loai mau rong
for df in (train_df, test_df):
    df["problem_vi"] = df["problem_vi"].astype(str).str.strip()
    df["solution_vi"] = df["solution_vi"].astype(str).str.strip()

    df.drop(
        df[
            (df["problem_vi"] == "") |
            (df["solution_vi"] == "")
        ].index,
        inplace=True
    )

# Tao thu muc data
from config import PROCESSED_DIR, setup_utf8

setup_utf8()
output_dir = PROCESSED_DIR
output_dir.mkdir(parents=True, exist_ok=True)

# Luu file CSV UTF-8
train_df.to_csv(
    output_dir / "algebra_train.csv",
    index=False,
    encoding="utf-8-sig"
)

test_df.to_csv(
    output_dir / "algebra_test.csv",
    index=False,
    encoding="utf-8-sig"
)

print("\nTrain sau xu ly:", len(train_df))
print("Test sau xu ly:", len(test_df))
print("Da luu du lieu tai:", output_dir.resolve())

print("\nVi du de bai:")
print(train_df.iloc[0]["problem_vi"])

print("\nVi du loi giai:")
print(train_df.iloc[0]["solution_vi"])
