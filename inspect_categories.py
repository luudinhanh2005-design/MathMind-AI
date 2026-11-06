import pandas as pd

from config import TRAIN_CLASSIFIED_CSV

df = pd.read_csv(TRAIN_CLASSIFIED_CSV)

print("=== TYPE GỐC ===")
print(df["type"].value_counts(dropna=False).head(20))

print("\n=== 20 MẪU OTHER ===")
samples = df[df["category"] == "other"].sample(
    min(20, len(df)), random_state=42
)

for i, row in samples.iterrows():
    print("\n---")
    print("TYPE:", row["type"])
    print("PROBLEM:", row["problem"][:500])