import pandas as pd

df = pd.read_csv("data/processed/algebra_train_classified.csv")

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