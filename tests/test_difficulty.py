"""Test phân loại độ khó và các giá trị cấu hình suy ra từ .env."""

import pandas as pd

import config
import difficulty_model
import validate_difficulty


def test_hard_keywords_mark_hard():
    assert config.classify_difficulty(
        "Giải bất phương trình x^2 - 5x + 6 > 0"
    ) == "hard"
    assert config.classify_difficulty(
        "Cho tam giác ABC nội tiếp đường tròn (O). Chứng minh rằng AB = AC."
    ) == "hard"


def test_simple_arithmetic_is_easy():
    assert config.classify_difficulty("Tính 2 + 3") == "easy"
    assert config.classify_difficulty("Tính giá trị của 2^3 + 1") == "easy"


def test_empty_question_is_easy():
    assert config.classify_difficulty("   ") == "easy"


def test_reasoning_effort_is_normalized():
    # Giá trị lạ ("auto") không được gửi thẳng cho provider.
    assert config._normalize_reasoning("auto") == ""
    assert config._normalize_reasoning("HIGH") == "high"
    assert config._normalize_reasoning("") == ""
    assert config._normalize_reasoning("medium") == "medium"


def test_runtime_config_reports_effective_values():
    payload = config.runtime_config()
    assert payload["top_k"] == config.TOP_K
    assert payload["reasoning_effort_hard"] in {"", *config.VALID_REASONING_EFFORTS}
    assert payload["self_consistency_n"] >= 1
    assert payload["retrieval_only"] in {"always", "fallback", "off"}
    assert isinstance(payload["auto_provider_order"], list)


def test_short_hard_topic_is_forced_hard():
    """Câu ngắn nhưng rõ ràng vận dụng cao không được đoán easy."""
    assert config.classify_difficulty(
        "Giải bất phương trình x^2 - 5x + 6 > 0"
    ) == "hard"
    assert config.classify_difficulty("Tính xác suất để có ít nhất 2 mặt ngửa") == "hard"


def test_model_artifact_is_consistent():
    model = difficulty_model.load_model()
    assert model is not None
    assert model["feature_version"] == difficulty_model.FEATURE_VERSION
    size = len(difficulty_model.extract_features("Tính 2 + 3"))
    assert len(model["means"]) == size
    assert len(model["stds"]) == size
    assert len(model["coef"]) == size


def test_hard_probability_in_range():
    probability = difficulty_model.hard_probability(
        "Cho tam giác ABC nội tiếp đường tròn (O). Chứng minh AB = AC."
    )
    assert probability is not None
    assert 0.0 <= probability <= 1.0


def test_missing_model_falls_back_to_keywords(monkeypatch):
    monkeypatch.setattr(difficulty_model, "load_model", lambda path=None: None)
    assert difficulty_model.classify("Giải bất phương trình x - 1 > 0") == "hard"
    assert difficulty_model.classify("Tính 2 + 3") == "easy"


def test_validate_difficulty_counts_confusion_matrix():
    frame = pd.DataFrame(
        {
            "problem_vi": [
                "Tính 2 + 3",
                "Cho tam giác ABC. Chứng minh AB = AC.",
                "Tính 5 + 7",
                "Giải bất phương trình x - 1 > 0",
            ],
            "level": ["Level 1", "Level 5", "Level 2", "Level 4"],
        }
    )
    result = validate_difficulty.evaluate(frame, {"Level 4", "Level 5"})
    assert result["n"] == 4
    assert result["tp"] + result["fn"] == 2
    assert result["fp"] + result["tn"] == 2
    assert 0.0 <= result["accuracy"] <= 1.0
