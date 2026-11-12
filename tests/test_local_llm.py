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

    resolution = resolve_base(adapter, override="", models_dir=tmp_path)
    assert resolution.is_local is True
    assert Path(resolution.value) == base_dir


def test_resolve_base_tra_ve_hf_id_khi_thieu(tmp_path: Path) -> None:
    adapter = select_adapter(models_dir=write_adapters(tmp_path))
    assert adapter is not None
    resolution = resolve_base(adapter, override="", models_dir=tmp_path)
    assert resolution.is_local is False
    assert resolution.value == "Qwen/Qwen3-4B"


def test_is_available_false_khi_chua_co_adapter(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(local_llm, "MODELS_DIR", tmp_path)
    assert local_llm.is_available() is False
    assert local_llm.model_name() == "local"


def write_adapters(root: Path) -> Path:
    write_adapter(root, "qwen3_4b_math_final")
    return root
