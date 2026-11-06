
from datasets import load_dataset

print("Dang tai dataset Vietnamese-MATH...")

dataset = load_dataset(
    "ura-hcmut/Vietnamese-MATH",
    "algebra"
)

print("\n=== THONG TIN DATASET ===")
print(dataset)

split = "train"
data = dataset[split]

print("\n=== SO LUONG MAU ===")
print(len(data))

print("\n=== CAC COT DU LIEU ===")
print(data.column_names)

print("\n=== MAU DU LIEU DAU TIEN ===")
print(data[0])
