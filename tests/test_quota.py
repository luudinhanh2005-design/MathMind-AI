import quota


def test_increment_and_remaining(tmp_path, monkeypatch):
    monkeypatch.setattr(quota, "QUOTA_PATH", tmp_path / "quota.json")
    monkeypatch.setitem(quota.DAILY_REQUEST_LIMITS, "groq", 2)

    assert quota.get_usage("groq") == 0
    assert quota.remaining("groq") == 2
    quota.increment("groq")
    assert quota.remaining("groq") == 1
    quota.increment("groq")
    assert not quota.is_available("groq")


def test_mark_exhausted(tmp_path, monkeypatch):
    monkeypatch.setattr(quota, "QUOTA_PATH", tmp_path / "quota.json")
    monkeypatch.setitem(quota.DAILY_REQUEST_LIMITS, "openrouter", 45)

    quota.mark_exhausted("openrouter")
    assert quota.remaining("openrouter") == 0
    assert not quota.is_available("openrouter")


def test_unlimited_provider(tmp_path, monkeypatch):
    monkeypatch.setattr(quota, "QUOTA_PATH", tmp_path / "quota.json")
    monkeypatch.setitem(quota.DAILY_REQUEST_LIMITS, "ollama", 0)

    assert quota.remaining("ollama") is None
    assert quota.is_available("ollama")
