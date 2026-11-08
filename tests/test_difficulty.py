"""Test phân loại độ khó và các giá trị cấu hình suy ra từ .env."""

import config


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
