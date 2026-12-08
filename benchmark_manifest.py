"""Benchmark manifest helpers (TASK 07.2).

Mục tiêu: ghi manifest ngay khi benchmark bắt đầu và cập nhật sau khi kết thúc,
với thông tin identity / runtime / sampling / hardware / git best-effort.

Nguyên tắc:
- Không bịa giá trị. Trường không xác minh được -> null/UNKNOWN kèm reason.
- Không ghi API key / secret.
- Không làm thay đổi format report/predictions cũ.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

_GIT_CANDIDATES = (
    r"C:\Program Files\Git\cmd\git.exe",
    r"C:\Program Files (x86)\Git\cmd\git.exe",
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Git", "cmd", "git.exe"),
)


def utc_iso(epoch: float | None = None) -> str:
    """ISO-8601 UTC từ epoch (mặc định now)."""
    import datetime

    moment = datetime.datetime.fromtimestamp(
        time.time() if epoch is None else epoch, tz=datetime.timezone.utc
    )
    return moment.isoformat()


def sha256_file(path: str | os.PathLike[str]) -> str | None:
    """SHA256 streaming; trả None nếu không đọc được."""
    try:
        target = Path(path)
        if not target.is_file():
            return None
        digest = hashlib.sha256()
        with open(target, "rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()
    except Exception:
        return None


def find_git(project_root: str | os.PathLike[str]) -> str | None:
    exe = shutil.which("git")
    if exe:
        return exe
    for candidate in _GIT_CANDIDATES:
        if candidate and Path(candidate).is_file():
            return candidate
    return None


def _run_git(exe: str, project_root: str, args: list[str], timeout: int = 15) -> str | None:
    try:
        result = subprocess.run(
            [exe, "-c", f"safe.directory={project_root}", *args],
            cwd=project_root,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip()
    except Exception:
        return None


def git_info(project_root: str | os.PathLike[str]) -> dict[str, Any]:
    """Best-effort git metadata. Không bao giờ tạo hash giả."""
    root = str(project_root)
    exe = find_git(root)
    if not exe:
        return {
            "available": False,
            "reason": "git executable not found",
            "commit": "UNKNOWN",
            "branch": "UNKNOWN",
            "dirty": "UNKNOWN",
            "changed_files": [],
            "git_exe": None,
        }

    commit = _run_git(exe, root, ["rev-parse", "HEAD"])
    if commit is None:
        return {
            "available": False,
            "reason": "git command failed (dubious ownership or not a repo?)",
            "commit": "UNKNOWN",
            "branch": "UNKNOWN",
            "dirty": "UNKNOWN",
            "changed_files": [],
            "git_exe": exe,
        }

    branch = _run_git(exe, root, ["rev-parse", "--abbrev-ref", "HEAD"]) or "UNKNOWN"
    status = _run_git(exe, root, ["status", "--porcelain"]) or ""
    changed = [line for line in status.splitlines() if line.strip()]
    return {
        "available": True,
        "reason": None,
        "commit": commit,
        "branch": branch,
        "dirty": bool(changed),
        "changed_count": len(changed),
        "changed_files": changed[:200],
        "git_exe": exe,
    }


def hardware_info() -> dict[str, Any]:
    """CPU/RAM/GPU/OS best-effort."""
    info: dict[str, Any] = {
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "cpu": {},
        "ram": {},
        "gpu": {},
        "packages": {},
    }
    try:
        import psutil  # type: ignore

        info["cpu"] = {
            "logical_cores": psutil.cpu_count(logical=True),
            "physical_cores": psutil.cpu_count(logical=False),
            "processor": platform.processor(),
        }
        vm = psutil.virtual_memory()
        info["ram"] = {
            "total_bytes": int(vm.total),
            "available_bytes": int(vm.available),
        }
        info["packages"] = {"psutil": psutil.__version__}
    except Exception as error:  # noqa: BLE001
        info["cpu"] = {"processor": platform.processor(), "error": str(error)}
        info["ram"] = {"total_bytes": None, "error": str(error)}

    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        lines = [line.strip() for line in out.stdout.splitlines() if line.strip()]
        if out.returncode == 0 and lines:
            gpus = []
            for line in lines:
                parts = [part.strip() for part in line.split(",")]
                gpus.append(
                    {
                        "name": parts[0] if len(parts) > 0 else None,
                        "vram": parts[1] if len(parts) > 1 else None,
                        "driver": parts[2] if len(parts) > 2 else None,
                    }
                )
            info["gpu"] = {"available": True, "devices": gpus}
        else:
            info["gpu"] = {"available": False, "reason": "nvidia-smi unavailable"}
    except Exception as error:  # noqa: BLE001
        info["gpu"] = {"available": False, "reason": f"{type(error).__name__}: {error}"}

    return info


def server_props(endpoint: str, timeout: float = 5.0) -> dict[str, Any]:
    """Snapshot /props (không chứa secret)."""
    try:
        import urllib.request

        url = endpoint.rstrip("/") + "/props"
        with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except Exception as error:  # noqa: BLE001
        return {"error": f"{type(error).__name__}: {error}", "url": endpoint}


def sampling_env() -> dict[str, str]:
    keys = (
        "LOCAL_TEMPERATURE",
        "LOCAL_TOP_P",
        "LOCAL_TOP_K",
        "LOCAL_MIN_P",
        "LOCAL_REPEAT_PENALTY",
        "LOCAL_REPEAT_LAST_N",
        "LOCAL_PRESENCE_PENALTY",
        "LOCAL_FREQUENCY_PENALTY",
        "LOCAL_SEED",
    )
    return {key: os.getenv(key, "") for key in keys}


def build_start_manifest(
    *,
    run_id: str,
    dataset_path: str | os.PathLike[str],
    dataset_sha256: str | None,
    question_ids: list[int],
    eval_csv_rows: int,
    model_path: str | None,
    model_name_value: str | None,
    server: dict[str, Any],
    props: dict[str, Any],
    config_snapshot: dict[str, Any],
    args: dict[str, Any],
    execution: dict[str, Any],
    prompt_version: str | None,
    evaluator_hash: str | None,
    git: dict[str, Any],
    hardware: dict[str, Any],
    started_epoch: float,
    client_sampling: dict[str, Any] | None = None,
    code_hashes: dict[str, Any] | None = None,
) -> dict[str, Any]:
    model_size = None
    model_mtime = None
    try:
        if model_path:
            target = Path(model_path)
            if target.is_file():
                model_size = target.stat().st_size
                model_mtime = target.stat().st_mtime
    except Exception:
        pass

    model_details = {}
    try:
        details = (props.get("default_generation_settings") or {})
        if details:
            model_details = {"n_ctx": details.get("n_ctx")}
    except Exception:
        pass

    server_params = (props.get("default_generation_settings") or {}).get("params")
    if client_sampling is None:
        # Fallback cho caller cũ: dùng cấu hình provider (có thể khác request thực tế).
        effective_client = {
            "temperature": config_snapshot.get("temperature"),
            "top_p": None,
            "max_tokens": config_snapshot.get("max_output_tokens"),
            "source": "config_snapshot_fallback",
        }
    else:
        effective_client = dict(client_sampling)
        effective_client.setdefault("source", "local_llm.effective_sampling")

    return {
        "manifest_schema_version": "task072/1",
        "run_id": run_id,
        "start_time_utc": utc_iso(started_epoch),
        "end_time_utc": None,
        "duration_seconds": None,
        "status": "running",
        "dataset": {
            "path": str(dataset_path),
            "sha256": dataset_sha256,
            "question_count": eval_csv_rows,
            "question_ids": question_ids,
        },
        "model": {
            "model_path": str(model_path) if model_path else None,
            "model_name": model_name_value,
            "model_sha256": None,  # điền ở finalize (hash file lớn)
            "model_size_bytes": model_size,
            "mtime_epoch": model_mtime,
            "quantization": server.get("ftype"),
            "context_length": model_details.get("n_ctx") or config_snapshot.get("local_max_context"),
            "parameter_count": None,
            "server": server,
        },
        "code": {
            "prompt_version": prompt_version,
            "prompt_hash": prompt_version,
            "prompt_hash_algorithm": "sha1[:8] of SYSTEM_PROMPT (from prompts.PROMPT_VERSION)",
            "evaluator_hash": evaluator_hash,
            "file_hashes": code_hashes or {},
            "git": git,
        },
        "config": config_snapshot,
        "args": args,
        "execution": execution,
        "sampling": {
            "client_effective_sampling": effective_client,
            "provider_config": {
                "temperature": config_snapshot.get("temperature"),
                "max_output_tokens": config_snapshot.get("max_output_tokens"),
                "local_seed": config_snapshot.get("local_seed"),
            },
            "sampling_env": sampling_env(),
            "request_sampling_parameters": None,  # điền ở finalize từ local_llm
            "server_default_sampling": server_params,
            "resolved_effective_sampling": None,  # điền ở finalize
            "inherited_from_server_defaults": [],
            "enable_thinking": config_snapshot.get("local_enable_thinking"),
        },
        "runtime": {
            "runtime_name": "llama.cpp/llama-server",
            "runtime_version": props.get("build_info"),
            "server_endpoint": server.get("url"),
            "server_health": server.get("health"),
            "server_props_snapshot": props,
        },
        "hardware": hardware,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
        },
    }


def _existing_manifest(path: Path) -> dict[str, Any] | None:
    try:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return None


def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    tmp.replace(path)


def mark_interrupted(path: Path) -> bool:
    """Đánh dấu run đang ``running`` thành ``interrupted`` khi process thoát bất thường.

    Được gọi qua ``atexit``. Không ghi đè run đã ``completed``/``failed``.
    Trả về True nếu có cập nhật.
    """
    current = _existing_manifest(path)
    if not current or current.get("status") != "running":
        return False
    ended = time.time()
    current["status"] = "interrupted"
    current["end_time_utc"] = utc_iso(ended)
    started = None
    try:
        import datetime

        started = datetime.datetime.fromisoformat(current["start_time_utc"]).timestamp()
    except Exception:
        started = None
    current["duration_seconds"] = (
        round(ended - started, 3) if started is not None else None
    )
    current["last_updated_utc"] = utc_iso(ended)
    current["error"] = "process exited before finalize_manifest (atexit marker)"
    write_manifest(path, current)
    return True


def finalize_manifest(
    manifest: dict[str, Any],
    *,
    summary: dict[str, Any],
    ended_epoch: float,
    run_status: str = "completed",
    model_sha256: str | None = None,
    request_sampling: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    manifest["end_time_utc"] = utc_iso(ended_epoch)
    started = None
    try:
        import datetime

        started = datetime.datetime.fromisoformat(manifest["start_time_utc"]).timestamp()
    except Exception:
        started = None
    manifest["duration_seconds"] = (
        round(ended_epoch - started, 3) if started is not None else None
    )
    manifest["status"] = run_status
    if error:
        manifest["error"] = error
    if model_sha256 is not None:
        manifest["model"]["model_sha256"] = model_sha256
    if request_sampling:
        manifest["sampling"]["request_sampling_parameters"] = request_sampling

    # TASK 07.2: phân biệt giá trị client gửi tường minh vs default server.
    request = manifest["sampling"].get("request_sampling_parameters") or {}
    server_defaults = manifest["sampling"].get("server_default_sampling") or {}
    resolved: dict[str, Any] = {}
    inherited: list[str] = []
    for key in (
        "temperature",
        "top_p",
        "top_k",
        "min_p",
        "repeat_penalty",
        "repeat_last_n",
        "presence_penalty",
        "frequency_penalty",
        "seed",
    ):
        value = request.get(key)
        if value is not None:
            resolved[key] = value
        elif key in server_defaults:
            resolved[key] = server_defaults[key]
            inherited.append(key)
    if resolved.get("seed") == 4294967295:
        resolved["seed_semantics"] = "random_sentinel"
    manifest["sampling"]["resolved_effective_sampling"] = resolved or None
    manifest["sampling"]["inherited_from_server_defaults"] = inherited
    manifest["sampling"]["regime"] = (
        "greedy"
        if request.get("temperature") == 0
        else ("sampled" if request.get("temperature") is not None else "unknown")
    )
    manifest["last_updated_utc"] = utc_iso(ended_epoch)

    manifest["result"] = {
        "num_questions": summary.get("num_questions"),
        "num_evaluated": summary.get("num_evaluated"),
        "num_errors": summary.get("num_errors"),
        "accuracy": summary.get("accuracy"),
        "legacy_accuracy": summary.get("legacy_accuracy"),
        "pass": (summary.get("evaluator") or {}).get("pass"),
        "fail": (summary.get("evaluator") or {}).get("fail"),
        "unparseable": (summary.get("evaluator") or {}).get("unparseable"),
        "mean_latency": summary.get("mean_latency"),
        "latency_p50": summary.get("latency_p50"),
        "latency_p95": summary.get("latency_p95"),
        "truncated": summary.get("truncated"),
        "total_tokens": summary.get("total_tokens"),
    }
    return manifest
