
import pandas as pd

df = pd.read_csv("data/processed/algebra_train_classified.csv")

categories = [
    "expression",
    "integer_problem",
    "equation",
    "geometry",
    "word_problem",
    "function",
    "sequence",
    "quadratic",
    "exponent_radical",
    "other"
]

for category in categories:
    subset = df[df["category"] == category]

    print(f"\n{'=' * 60}")
    print(f"CATEGORY: {category} | TOTAL: {len(subset)}")

    for problem in subset["problem"].head(5):
        print("-", str(problem)[:250])
