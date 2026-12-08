from datasets import load_dataset
import os

print("Dang tai Viet-Geometry-VQA...")

ds = load_dataset("5CD-AI/Viet-Geometry-VQA")

print("\n===== THONG TIN DATASET =====")
print(ds)

for split in ds:
    print(f"\nSplit: {split}")
    print("So mau:", len(ds[split]))
    print("Cac cot:", ds[split].column_names)

print("\n===== LUU DATASET =====")

output_path = "datasets/Viet-Geometry-VQA"

os.makedirs("datasets", exist_ok=True)

ds.save_to_disk(output_path)

print("Da luu tai:", os.path.abspath(output_path))
