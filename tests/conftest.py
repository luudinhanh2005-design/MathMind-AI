"""Cấu hình chung cho pytest."""

import pytest

import config as project_config
import observability
import verifier


@pytest.fixture(autouse=True)
def run_verifier_inline(monkeypatch):
    """Chạy verifier trực tiếp trong test để không spawn subprocess.

    ``VERIFY_TIMEOUT=0`` là chế độ dành cho batch/test offline; logic kiểm
    chứng không đổi, chỉ bỏ lớp timeout bằng tiến trình con.
    """
    monkeypatch.setattr(verifier, "VERIFY_TIMEOUT", 0)
    monkeypatch.setattr(verifier, "VERIFY_ENABLED", True)
    monkeypatch.setattr(verifier, "VERIFY_MODE", "auto")
    # Không ghi log thật khi chạy test.
    monkeypatch.setattr(observability, "RUN_LOG_ENABLED", False)
    # Không dùng answer cache giữa các test (mỗi test dùng generator giả).
    monkeypatch.setattr(project_config, "CACHE_ENABLED", False)
