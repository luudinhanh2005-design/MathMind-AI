
import pandas as pd

from config import TRAIN_CLASSIFIED_CSV, setup_utf8

setup_utf8()
df = pd.read_csv(TRAIN_CLASSIFIED_CSV)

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
