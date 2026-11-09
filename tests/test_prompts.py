from prompts import NO_CONTEXT_NOTE, SYSTEM_PROMPT, build_messages, build_user_prompt


def test_prompt_requires_dollar_delimiters():
    assert "$...$" in SYSTEM_PROMPT
    assert "$$...$$" in SYSTEM_PROMPT


def test_prompt_includes_question_and_context():
    prompt = build_user_prompt("Giải x + 1 = 2", "Bài tham khảo: x = 1")
    assert "Giải x + 1 = 2" in prompt
    assert "Bài tham khảo" in prompt
    assert "\\boxed{}" in prompt


def test_prompt_without_context_uses_note():
    prompt = build_user_prompt("Giải x + 1 = 2")
    assert NO_CONTEXT_NOTE in prompt


def test_build_messages_roles():
    messages = build_messages("Đề", "Ngữ cảnh")
    assert [message["role"] for message in messages] == ["system", "user"]
    assert "Đề" in messages[1]["content"]
