from cache import ResponseCache


def test_cache_roundtrip(tmp_path):
    cache = ResponseCache(tmp_path, ttl_days=1)
    messages = [{"role": "user", "content": "Giải phương trình x = 1"}]
    key = cache.key_for("groq", "model-a", messages, 0.2, 100)

    assert cache.get(key) is None
    cache.set(key, {"text": "x = 1"})
    assert cache.get(key) == {"text": "x = 1"}


def test_cache_key_changes_with_model(tmp_path):
    cache = ResponseCache(tmp_path)
    messages = [{"role": "user", "content": "câu hỏi"}]

    key_a = cache.key_for("groq", "model-a", messages, 0.2, 100)
    key_b = cache.key_for("groq", "model-b", messages, 0.2, 100)
    assert key_a != key_b


def test_cache_ttl_expiry(tmp_path, monkeypatch):
    cache = ResponseCache(tmp_path, ttl_days=1)
    messages = [{"role": "user", "content": "câu hỏi"}]
    key = cache.key_for("groq", "model-a", messages, 0.2, 100)

    monkeypatch.setattr("cache.time.time", lambda: 0.0)
    cache.set(key, {"text": "cũ"})
    monkeypatch.setattr("cache.time.time", lambda: 2 * 86400)
    assert cache.get(key) is None
