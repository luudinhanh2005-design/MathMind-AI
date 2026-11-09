"""Huấn luyện lại bộ phân loại độ khó và ghi ``data/models/difficulty.json``.

Chạy:
    python train_difficulty.py
    python train_difficulty.py --train data/processed/math_all_train.csv \\
        --test data/processed/math_all_test.csv

Mô hình là logistic regression trên ~80 đặc trưng bề mặt (xem
``difficulty_model.extract_features``). Suy luận chỉ cần Python thuần, không cần
scikit-learn; script này dùng numpy để huấn luyện.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import difficulty_model
from config import setup_utf8

LEVELS = ("Level 1", "Level 2", "Level 3", "Level 4", "Level 5")
# Level 4-5 được coi là "hard"; Level 1-2 là "easy"; Level 3 nằm giữa nhưng
# trong bài toán nhị phân này được gộp vào easy (định tuyến an toàn hơn sẽ
# dùng ngưỡng thấp để đẩy các ca mơ hồ sang hard).
HARD_LEVELS = {"Level 4", "Level 5"}


def _load(path: str) -> pd.DataFrame:
    frame = pd.read_csv(path, encoding="utf-8-sig")
    frame = frame[frame["level"].isin(LEVELS)].copy()
    frame["question"] = frame["problem_vi"].fillna("").astype(str)
    frame["target"] = frame["level"].isin(HARD_LEVELS).astype(int)
    return frame


def _matrix(frame: pd.DataFrame) -> np.ndarray:
    return np.array(
        [difficulty_model.extract_features(text) for text in frame["question"]],
        dtype=np.float64,
    )


def _sigmoid(values: np.ndarray) -> np.ndarray:
    positive = values >= 0
    result = np.empty_like(values)
    result[positive] = 1.0 / (1.0 + np.exp(-values[positive]))
    exponent = np.exp(values[~positive])
    result[~positive] = exponent / (1.0 + exponent)
    return result


def train_logistic(
    features: np.ndarray,
    target: np.ndarray,
    iterations: int = 3000,
    learning_rate: float = 0.05,
    l2: float = 1e-3,
) -> tuple[np.ndarray, float]:
    """Logistic regression full-batch bằng Adam, cân bằng lớp."""
    positive = target.sum()
    negative = len(target) - positive
    weights_per_sample = np.where(
        target == 1,
        len(target) / (2.0 * max(positive, 1)),
        len(target) / (2.0 * max(negative, 1)),
    )
    weights = np.zeros(features.shape[1], dtype=np.float64)
    bias = 0.0
    first_moment = np.zeros_like(weights)
    second_moment = np.zeros_like(weights)
    first_bias = 0.0
    second_bias = 0.0
    beta1, beta2, epsilon = 0.9, 0.999, 1e-8

    for step in range(1, iterations + 1):
        logits = features @ weights + bias
        probabilities = _sigmoid(logits)
        error = (probabilities - target) * weights_per_sample
        gradient = features.T @ error / len(target) + l2 * weights
        gradient_bias = float(error.mean())

        first_moment = beta1 * first_moment + (1 - beta1) * gradient
        second_moment = beta2 * second_moment + (1 - beta2) * gradient**2
        first_bias = beta1 * first_bias + (1 - beta1) * gradient_bias
        second_bias = beta2 * second_bias + (1 - beta2) * gradient_bias**2
        correction1 = 1 - beta1**step
        correction2 = 1 - beta2**step
        weights -= learning_rate * (first_moment / correction1) / (
            np.sqrt(second_moment / correction2) + epsilon
        )
        bias -= learning_rate * (first_bias / correction1) / (
            np.sqrt(second_bias / correction2) + epsilon
        )
    return weights, bias


def _label_metrics(
    predicted: np.ndarray, target: np.ndarray, threshold: float | None = None
) -> dict:
    true_positive = int(((predicted == 1) & (target == 1)).sum())
    false_positive = int(((predicted == 1) & (target == 0)).sum())
    false_negative = int(((predicted == 0) & (target == 1)).sum())
    true_negative = int(((predicted == 0) & (target == 0)).sum())
    precision = true_positive / max(true_positive + false_positive, 1)
    recall = true_positive / max(true_positive + false_negative, 1)
    accuracy = (true_positive + true_negative) / max(len(target), 1)
    result = {
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(
            2 * precision * recall / max(precision + recall, 1e-9), 4
        ),
        "tp": true_positive,
        "fp": false_positive,
        "fn": false_negative,
        "tn": true_negative,
    }
    if threshold is not None:
        result["threshold"] = round(threshold, 4)
    return result


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Huấn luyện bộ phân loại độ khó")
    parser.add_argument(
        "--train", default="data/processed/math_all_train.csv", help="CSV huấn luyện"
    )
    parser.add_argument(
        "--test", default="data/processed/math_all_test.csv", help="CSV kiểm tra"
    )
    parser.add_argument(
        "--out",
        default=str(difficulty_model.MODEL_PATH),
        help="Nơi ghi JSON trọng số",
    )
    parser.add_argument("--iterations", type=int, default=3000)
    parser.add_argument("--learning-rate", type=float, default=0.05)
    parser.add_argument("--l2", type=float, default=1e-3)
    parser.add_argument("--threshold", type=float, default=0.45)
    args = parser.parse_args()

    setup_utf8()
    train = _load(args.train)
    test = _load(args.test)
    features = _matrix(train)
    target = train["target"].to_numpy()
    means = features.mean(axis=0)
    stds = features.std(axis=0)
    stds[stds == 0] = 1.0
    normalized = (features - means) / stds

    weights, bias = train_logistic(
        normalized,
        target,
        iterations=args.iterations,
        learning_rate=args.learning_rate,
        l2=args.l2,
    )

    test_features = (_matrix(test) - means) / stds
    probabilities = _sigmoid(test_features @ weights + bias)
    target_test = test["target"].to_numpy()
    thresholds = (0.35, 0.40, 0.45, 0.50, 0.55, 0.60)
    print("Mô hình thô (chưa áp luật override) trên tập held-out:")
    for threshold in thresholds:
        predicted = (probabilities >= threshold).astype(int)
        metrics = _label_metrics(predicted, target_test, threshold)
        marker = " <-- chọn" if abs(threshold - args.threshold) < 1e-9 else ""
        print(
            f"  th={threshold:.2f}: acc={metrics['accuracy']:.3f} "
            f"P={metrics['precision']:.3f} R={metrics['recall']:.3f} "
            f"F1={metrics['f1']:.3f}{marker}"
        )

    # Chỉ số cuối cùng của classify() (đã gồm luật override chủ đề khó).
    # Tính trực tiếp từ trọng số vừa huấn luyện, không đọc lại file cũ.
    model_hard = probabilities >= args.threshold
    strong_hard = np.array(
        [
            any(term in text.lower() for term in difficulty_model.STRONG_HARD_TERMS)
            for text in test["question"]
        ]
    )
    final_predictions = (model_hard | strong_hard).astype(int)
    final_metrics = _label_metrics(final_predictions, target_test)
    print(
        "Sau luật override: "
        f"acc={final_metrics['accuracy']:.3f} "
        f"P={final_metrics['precision']:.3f} R={final_metrics['recall']:.3f} "
        f"F1={final_metrics['f1']:.3f}"
    )

    payload = {
        "feature_version": difficulty_model.FEATURE_VERSION,
        "threshold": args.threshold,
        "means": [round(value, 6) for value in means.tolist()],
        "stds": [round(value, 6) for value in stds.tolist()],
        "coef": [round(value, 6) for value in weights.tolist()],
        "intercept": round(float(bias), 6),
        "trained_on": str(args.train),
        "tested_on": str(args.test),
        "metrics": final_metrics,
        "raw_model_metrics": _label_metrics(
            (probabilities >= args.threshold).astype(int),
            target_test,
            args.threshold,
        ),
    }
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Đã ghi {output}")

    names = difficulty_model.feature_names()
    order = np.argsort(-np.abs(weights))[:10]
    print("Đặc trưng ảnh hưởng mạnh nhất:")
    for index in order:
        print(f"  {names[index]:32s} {weights[index]:+.3f}")


if __name__ == "__main__":
    main()
