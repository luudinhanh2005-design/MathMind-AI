import json
from pathlib import Path

import local_llm
from local_llm import (
    _slugify,
    list_adapters,
    resolve_base,
    select_adapter,
)


def write_adapter(root: Path, name: str, base: str = "Qwen/Qwen3-4B") -> Path:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "adapter_config.json").write_text(
        json.dumps({"base_model_name_or_path": base, "r": 16, "lora_alpha": 32}),
        encoding="utf-8",
    )
    (folder / "adapter_model.safetensors").write_bytes(b"fake")
    return folder


def test_slugify_lay_ten_cuoi() -> None:
    assert _slugify("Qwen/Qwen3-4B") == "qwen3-4b"
    assert _slugify("Qwen/Qwen3-4B-Instruct-2507") == "qwen3-4b-instruct-2507"
    assert _slugify("qwen3-4b-base") == "qwen3-4b-base"


def test_list_adapters_bo_qua_thu_muc_khong_co_config(tmp_path: Path) -> None:
    write_adapter(tmp_path, "qwen3_4b_math_final")
    (tmp_path / "khong-phai-adapter").mkdir()
    found = list_adapters(tmp_path)
    assert [item.name for item in found] == ["qwen3_4b_math_final"]
    assert found[0].base_model == "Qwen/Qwen3-4B"


def test_select_adapter_uu_tien_final(tmp_path: Path) -> None:
    write_adapter(tmp_path, "checkpoint-1730")
    write_adapter(tmp_path, "qwen3_4b_math_final")
    selected = select_adapter(models_dir=tmp_path)
    assert selected is not None
    assert selected.name == "qwen3_4b_math_final"


def test_select_adapter_theo_ten(tmp_path: Path) -> None:
    write_adapter(tmp_path, "checkpoint-1730")
    write_adapter(tmp_path, "qwen3_4b_math_final")
    selected = select_adapter("checkpoint-1730", models_dir=tmp_path)
    assert selected is not None
    assert selected.name == "checkpoint-1730"


def test_select_adapter_khong_ton_tai(tmp_path: Path) -> None:
    write_adapter(tmp_path, "qwen3_4b_math_final")
    assert select_adapter("khong-co", models_dir=tmp_path) is None


def test_resolve_base_tim_thu_muc_cuc_bo(tmp_path: Path) -> None:
    adapter = select_adapter(models_dir=write_adapters(tmp_path))
    assert adapter is not None
    base_dir = tmp_path / "qwen3-4b"
    base_dir.mkdir()
    (base_dir / "config.json").write_text("{}", encoding="utf-8")
    (base_dir / "model.safetensors").write_bytes(b"fake")

    resolution = resolve_base(adapter, override="", models_dir=tmp_path)
    assert resolution.is_local is True
    assert Path(resolution.value) == base_dir


def test_resolve_base_bo_qua_base_tai_do(tmp_path: Path) -> None:
    """Có config.json nhưng thiếu shard trọng số => coi như chưa có base."""
    adapter = select_adapter(models_dir=write_adapters(tmp_path))
    assert adapter is not None
    base_dir = tmp_path / "qwen3-4b"
    base_dir.mkdir()
    (base_dir / "config.json").write_text("{}", encoding="utf-8")

    resolution = resolve_base(adapter, override="", models_dir=tmp_path)
    assert resolution.is_local is False
    assert resolution.value == "Qwen/Qwen3-4B"


def test_resolve_base_tra_ve_hf_id_khi_thieu(tmp_path: Path) -> None:
    adapter = select_adapter(models_dir=write_adapters(tmp_path))
    assert adapter is not None
    resolution = resolve_base(adapter, override="", models_dir=tmp_path)
    assert resolution.is_local is False
    assert resolution.value == "Qwen/Qwen3-4B"


def test_is_available_false_khi_chua_co_adapter(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(local_llm, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(local_llm, "LOCAL_BACKEND", "hf")
    assert local_llm.is_available() is False
    assert local_llm.model_name() == "local"


def test_resolve_max_new_tokens_la_cap_cung() -> None:
    # Engine xin 1800 nhưng .env đặt 512 -> không được vượt 512.
    assert local_llm._resolve_max_new_tokens(1800) <= local_llm.LOCAL_MAX_NEW_TOKENS
    assert local_llm._resolve_max_new_tokens(None) == local_llm.LOCAL_MAX_NEW_TOKENS
    assert local_llm._resolve_max_new_tokens(64) == 64


def write_adapters(root: Path) -> Path:
    write_adapter(root, "qwen3_4b_math_final")
    return root


def test_base_is_complete_theo_index(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    (base / "config.json").write_text("{}", encoding="utf-8")
    (base / "model.safetensors.index.json").write_text(
        json.dumps(
            {
                "weight_map": {
                    "a": "model-00001-of-00002.safetensors",
                    "b": "model-00002-of-00002.safetensors",
                }
            }
        ),
        encoding="utf-8",
    )
    (base / "model-00001-of-00002.safetensors").write_bytes(b"x" * 10)

    assert local_llm.base_is_complete(base) is False
    assert local_llm.missing_weight_files(base) == [
        "model-00002-of-00002.safetensors"
    ]

    (base / "model-00002-of-00002.safetensors").write_bytes(b"y" * 10)
    assert local_llm.base_is_complete(base) is True


def test_base_is_complete_voi_file_don(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    (base / "config.json").write_text("{}", encoding="utf-8")
    (base / "model.safetensors").write_bytes(b"")

    # File tồn tại nhưng rỗng (tải dở) => chưa dùng được.
    assert local_llm.base_is_complete(base) is False
    (base / "model.safetensors").write_bytes(b"z")
    assert local_llm.base_is_complete(base) is True


def test_cli_check_base_tra_ma_loi(tmp_path: Path, monkeypatch) -> None:
    base = tmp_path / "qwen3-4b"
    base.mkdir()
    (base / "config.json").write_text("{}", encoding="utf-8")
    assert local_llm._cli_check_base(["--check-base", str(base)]) == 1

    (base / "model.safetensors").write_bytes(b"z")
    assert local_llm._cli_check_base(["--check-base", str(base)]) == 0


def test_download_base_bo_qua_khi_da_du(tmp_path: Path, monkeypatch) -> None:
    import huggingface_hub

    target = tmp_path / "base"
    target.mkdir()
    (target / "config.json").write_text("{}", encoding="utf-8")
    (target / "model.safetensors").write_bytes(b"z")

    def boom(**kwargs):
        raise AssertionError("Không được tải lại khi base đã đủ")

    monkeypatch.setattr(huggingface_hub, "snapshot_download", boom)
    assert local_llm.download_base("Qwen/Qwen3-4B", target) == target


def test_download_base_tao_thu_muc_va_kiem_tra_config(tmp_path: Path, monkeypatch) -> None:
    import huggingface_hub

    calls: list[dict] = []

    def fake_snapshot(**kwargs):
        calls.append(kwargs)
        target = Path(kwargs["local_dir"])
        (target / "config.json").write_text("{}", encoding="utf-8")
        (target / "model.safetensors").write_bytes(b"z")
        return str(target)

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot)

    target = tmp_path / "qwen3-4b"
    result = local_llm.download_base("Qwen/Qwen3-4B", target)

    assert result == target
    assert calls[0]["repo_id"] == "Qwen/Qwen3-4B"
    assert (target / "model.safetensors").is_file()


def test_download_base_bao_loi_khi_thieu_file(tmp_path: Path, monkeypatch) -> None:
    import huggingface_hub

    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda **kwargs: "")

    try:
        local_llm.download_base("Qwen/Qwen3-4B", tmp_path / "base")
    except local_llm.LocalModelError:
        return
    raise AssertionError("Phải báo LocalModelError khi tải xong mà thiếu file")


def test_cli_download_khong_biet_repo(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(local_llm, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(local_llm, "LOCAL_BASE_MODEL", "")
    assert local_llm._cli_download(["--download-base"]) == 2


def test_cli_download_lay_repo_tu_adapter(tmp_path: Path, monkeypatch) -> None:
    import huggingface_hub

    write_adapter(tmp_path, "qwen3_4b_math_final")
    monkeypatch.setattr(local_llm, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(local_llm, "LOCAL_BASE_MODEL", "")

    seen: list[str] = []

    def fake_snapshot(**kwargs):
        seen.append(kwargs["repo_id"])
        target = Path(kwargs["local_dir"])
        (target / "config.json").write_text("{}", encoding="utf-8")
        (target / "model.safetensors").write_bytes(b"z")
        return str(target)

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot)

    assert local_llm._cli_download(["--download-base"]) == 0
    assert seen == ["Qwen/Qwen3-4B"]
