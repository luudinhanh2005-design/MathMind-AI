"""TASK 07.2: repair legacy manifests + rebuild determinism comparison.

Chạy sau khi tất cả repeat hoàn tất:

    python scripts/analyze_task072_determinism.py

Nguyên tắc:
- Không sửa result/status/thời gian của run.
- Chỉ chuẩn hoá các trường sampling bị thiếu/sai ở manifest phiên bản đầu,
  dựa trên dữ liệu đã ghi (sampling_env + request_sampling_parameters).
- Ghi rõ mọi thay đổi vào ``sampling.repair`` để audit được.
"""

from __future__ import annotations

import datetime
import json
import math
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from benchmark_manifest import write_manifest  # noqa: E402
from config import LOCAL_ENABLE_THINKING, LOCAL_MAX_NEW_TOKENS  # noqa: E402

REPORTS = PROJECT_ROOT / "reports" / "geometry_task07"
RUNS_DIR = PROJECT_ROOT / "data" / "evaluation" / "runs"

GROUPS: dict[str, dict] = {
    "B_temp0.2_seed42_solverOFF": {
        "label": "B: temp=0.2, seed=42, solver OFF",
        "device": "GPU",
        "temperature": 0.2,
        "seed": 42,
        "top_p": 0.9,
        "max_tokens": 3000,
        "regime": "sampled",
        "runs": [
            "task071_repeat01_20261208",
            "task071_repeat02_20261208",
            "task071_repeat03_20261208",
        ],
    },
    "A_temp0_seed42_solverOFF": {
        "label": "A: greedy temp=0, seed=42, solver OFF",
        "device": "GPU",
        "temperature": 0.0,
        "seed": 42,
        "top_p": 0.9,
        "max_tokens": 1536,
        "regime": "greedy",
        "runs": [
            "task072_greedy_repeat01_20261208",
            "task072_greedy_repeat02_20261208",
            "task072_greedy_repeat03_20261208",
        ],
    },
    "C_cpu_temp0_seed42_solverOFF": {
        "label": "C: CPU, greedy temp=0, seed=42, solver OFF",
        "device": "CPU",
        "temperature": 0.0,
        "seed": 42,
        "top_p": 0.9,
        "max_tokens": 1536,
        "regime": "greedy",
        "runs": [
            "task072_cpu_repeat01_20261208",
            "task072_cpu_repeat02_20261208",
            "task072_cpu_repeat03_20261208",
        ],
    },
}

SAMPLER_KEYS = (
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "repeat_penalty",
    "repeat_last_n",
    "presence_penalty",
    "frequency_penalty",
    "seed",
)


# ---------------------------------------------------------------------------
# Manifest repair
# ---------------------------------------------------------------------------
def _cast_env(env: dict, key: str, cast):
    raw = str(env.get(key, "")).strip()
    if raw == "":
        return None
    try:
        return cast(raw)
    except (TypeError, ValueError):
        return None


def reconstruct_client_sampling(manifest: dict) -> dict:
    env = manifest.get("sampling", {}).get("sampling_env") or {}
    values = {
        "temperature": _cast_env(env, "LOCAL_TEMPERATURE", float),
        "top_p": _cast_env(env, "LOCAL_TOP_P", float),
        "top_k": _cast_env(env, "LOCAL_TOP_K", int),
        "min_p": _cast_env(env, "LOCAL_MIN_P", float),
        "repeat_penalty": _cast_env(env, "LOCAL_REPEAT_PENALTY", float),
        "repeat_last_n": _cast_env(env, "LOCAL_REPEAT_LAST_N", int),
        "presence_penalty": _cast_env(env, "LOCAL_PRESENCE_PENALTY", float),
        "frequency_penalty": _cast_env(env, "LOCAL_FREQUENCY_PENALTY", float),
        "seed": _cast_env(env, "LOCAL_SEED", int),
    }
    effective = {
        "temperature": 0.2,
        "top_p": 0.9,
        "max_tokens": int(LOCAL_MAX_NEW_TOKENS),
        "enable_thinking": bool(LOCAL_ENABLE_THINKING),
    }
    effective.update({key: value for key, value in values.items() if value is not None})
    effective["source"] = "reconstructed_from_env+defaults (TASK 07.2 repair)"
    return effective


def _resolved_sampling(request: dict, server_defaults: dict) -> tuple[dict, list[str]]:
    resolved: dict = {}
    inherited: list[str] = []
    for key in SAMPLER_KEYS:
        value = request.get(key)
        if value is not None:
            resolved[key] = value
        elif key in server_defaults:
            resolved[key] = server_defaults[key]
            inherited.append(key)
    if resolved.get("seed") == 4294967295:
        resolved["seed_semantics"] = "random_sentinel"
    return resolved, inherited


def repair_manifest(run_id: str) -> dict:
    path = RUNS_DIR / run_id / "manifest.json"
    if not path.is_file():
        return {"run_id": run_id, "status": "missing_manifest"}

    manifest = json.loads(path.read_text(encoding="utf-8"))
    sampling = manifest.setdefault("sampling", {})
    request = sampling.get("request_sampling_parameters") or {}
    server_defaults = sampling.get("server_default_sampling") or {}

    reconstructed = reconstruct_client_sampling(manifest)
    current = sampling.get("client_effective_sampling") or {}

    needs_client_fix = (
        current.get("temperature") != reconstructed.get("temperature")
        or current.get("top_p") != reconstructed.get("top_p")
        or current.get("top_k") != reconstructed.get("top_k")
        or current.get("min_p") != reconstructed.get("min_p")
        or current.get("repeat_penalty") != reconstructed.get("repeat_penalty")
        or current.get("seed") != reconstructed.get("seed")
        or current.get("max_tokens") != reconstructed.get("max_tokens")
    )

    resolved, inherited = _resolved_sampling(request, server_defaults)
    needs_resolved_fix = sampling.get("resolved_effective_sampling") != (resolved or None)
    runtime = manifest.setdefault("runtime", {})
    needs_health_fix = (
        not runtime.get("server_health")
        and bool(((manifest.get("model") or {}).get("server") or {}).get("id"))
    )

    if not needs_client_fix and not needs_resolved_fix and not needs_health_fix:
        return {"run_id": run_id, "status": "already_ok"}

    changes: list[str] = []
    if needs_client_fix:
        existing_repair = sampling.get("repair") or {}
        existing_repair.setdefault(
            "original_client_effective_sampling", current
        )
        existing_repair["repaired_at_utc"] = datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat()
        existing_repair["reason"] = (
            "manifest phiên bản đầu ghi config.TEMPERATURE thay vì sampling thực tế của local_llm"
        )
        existing_repair["source_of_truth"] = (
            "sampling.request_sampling_parameters + sampling.sampling_env"
        )
        sampling["repair"] = existing_repair
        sampling["client_effective_sampling"] = reconstructed
        sampling["provider_config"] = {
            "temperature": (manifest.get("config") or {}).get("temperature"),
            "max_output_tokens": (manifest.get("config") or {}).get("max_output_tokens"),
            "local_seed": (manifest.get("config") or {}).get("local_seed"),
        }
        changes.append("client_effective_sampling")
        changes.append("provider_config")

    sampling["resolved_effective_sampling"] = resolved or None
    sampling["inherited_from_server_defaults"] = inherited
    sampling["regime"] = (
        "greedy"
        if request.get("temperature") == 0
        else ("sampled" if request.get("temperature") is not None else "unknown")
    )
    if needs_resolved_fix:
        changes.append("resolved_effective_sampling")
        changes.append("inherited_from_server_defaults")

    runtime = manifest.setdefault("runtime", {})
    if needs_health_fix:
        server = (manifest.get("model") or {}).get("server") or {}
        if server.get("id"):
            runtime["server_health"] = "ok (inferred: /v1/models responded)"
            changes.append("runtime.server_health")

    checks = {
        "request_temperature_matches_reconstructed": (
            request.get("temperature") == reconstructed.get("temperature")
        ),
        "request_top_p_matches_reconstructed": (
            request.get("top_p") == reconstructed.get("top_p")
        ),
        "request_max_tokens_matches_reconstructed": (
            request.get("max_tokens") == reconstructed.get("max_tokens")
        ),
    }
    if "repair" in sampling:
        previous_fields = sampling["repair"].get("fields_changed") or []
        sampling["repair"]["fields_changed"] = sorted(
            set(previous_fields) | set(changes)
        )
        sampling["repair"]["checks"] = checks

    manifest["manifest_schema_version"] = "task072/1"
    manifest["last_updated_utc"] = datetime.datetime.now(
        datetime.timezone.utc
    ).isoformat()
    write_manifest(path, manifest)
    return {
        "run_id": run_id,
        "status": "repaired",
        "changes": changes,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
def _normalize(value: str) -> str:
    try:
        from answer_equivalence import _prepare

        parsed, _ = _prepare(str(value or ""))
        return parsed
    except Exception:
        return str(value or "").strip()


def _load_group(name: str, run_ids: list[str]) -> tuple[pd.DataFrame, dict]:
    frames = []
    accuracies = []
    loaded_runs = []
    for index, run_id in enumerate(run_ids, start=1):
        run_dir = RUNS_DIR / run_id
        report_path = run_dir / "report.json"
        predictions_path = run_dir / "predictions.csv"
        if not report_path.is_file() or not predictions_path.is_file():
            continue
        report = json.loads(report_path.read_text(encoding="utf-8"))
        predictions = pd.read_csv(predictions_path)
        predictions["run_label"] = f"run{index}"
        predictions["run_id"] = run_id
        frames.append(predictions)
        accuracies.append(float(report.get("accuracy", 0.0)))
        loaded_runs.append(run_id)

    if not frames:
        return pd.DataFrame(), {"runs": [], "error": "no completed runs"}

    merged = frames[0][["id", "level", "reference"]].copy()
    for frame in frames:
        label = frame["run_label"].iloc[0]
        merged = merged.merge(
            frame[["id", "prediction", "evaluator_verdict", "latency"]].rename(
                columns={
                    "prediction": f"pred_{label}",
                    "evaluator_verdict": f"verdict_{label}",
                    "latency": f"lat_{label}",
                }
            ),
            on="id",
            how="left",
        )

    labels = [frame["run_label"].iloc[0] for frame in frames]
    verdict_cols = [f"verdict_{label}" for label in labels]
    pred_cols = [f"pred_{label}" for label in labels]

    merged["verdict_stable"] = merged[verdict_cols].nunique(axis=1) == 1
    merged["exact_output_stable"] = merged[pred_cols].astype(str).nunique(axis=1) == 1
    for label in labels:
        merged[f"norm_{label}"] = merged[f"pred_{label}"].map(_normalize)
    norm_cols = [f"norm_{label}" for label in labels]
    merged["normalized_answer_stable"] = merged[norm_cols].nunique(axis=1) == 1
    merged["output_changed_verdict_same"] = (
        ~merged["exact_output_stable"] & merged["verdict_stable"]
    )
    merged["answer_changed_verdict_changed"] = (
        ~merged["normalized_answer_stable"] & ~merged["verdict_stable"]
    )
    merged["group"] = name
    merged["n_runs_in_group"] = len(labels)
    meta = GROUPS[name]
    merged["device"] = meta["device"]
    merged["sampling_temperature"] = meta["temperature"]
    merged["sampling_seed"] = meta["seed"]
    merged["sampling_top_p"] = meta["top_p"]
    merged["sampling_max_tokens"] = meta["max_tokens"]
    merged["sampling_regime"] = meta["regime"]

    pass_counts = merged[verdict_cols].eq("PASS").sum(axis=1)
    majority = (len(labels) + 1) // 2
    merged["pass_count"] = pass_counts
    merged["majority_pass"] = pass_counts >= majority

    pairwise = []
    for i in range(len(labels)):
        for j in range(i + 1, len(labels)):
            equal = int(
                (
                    merged[pred_cols[i]].astype(str)
                    == merged[pred_cols[j]].astype(str)
                ).sum()
            )
            pairwise.append({"pair": f"{labels[i]}-{labels[j]}", "exact_equal": equal})

    summary = {
        "label": GROUPS[name]["label"],
        "device": GROUPS[name]["device"],
        "temperature": GROUPS[name]["temperature"],
        "seed": GROUPS[name]["seed"],
        "regime": GROUPS[name]["regime"],
        "runs": loaded_runs,
        "num_runs": len(labels),
        "accuracies": accuracies,
        "accuracy_mean": float(sum(accuracies) / len(accuracies)),
        "accuracy_std_sample": (
            float(pd.Series(accuracies).std(ddof=1)) if len(accuracies) > 1 else 0.0
        ),
        "accuracy_range": float(max(accuracies) - min(accuracies)),
        "verdict_stable": (
            int(merged["verdict_stable"].sum()) if len(labels) > 1 else None
        ),
        "exact_output_stable": (
            int(merged["exact_output_stable"].sum()) if len(labels) > 1 else None
        ),
        "normalized_answer_stable": (
            int(merged["normalized_answer_stable"].sum()) if len(labels) > 1 else None
        ),
        "output_changed_verdict_same": (
            int(merged["output_changed_verdict_same"].sum())
            if len(labels) > 1
            else None
        ),
        "answer_changed_verdict_changed": (
            int(merged["answer_changed_verdict_changed"].sum())
            if len(labels) > 1
            else None
        ),
        "unstable_verdict_ids": (
            merged.loc[~merged["verdict_stable"], "id"].astype(int).tolist()
            if len(labels) > 1
            else []
        ),
        "unstable_exact_ids": (
            merged.loc[~merged["exact_output_stable"], "id"].astype(int).tolist()
            if len(labels) > 1
            else []
        ),
        "any_pass_ids": int((pass_counts > 0).sum()),
        "all_pass_ids": int((pass_counts == len(labels)).sum()),
        "never_pass_ids": int((pass_counts == 0).sum()),
        "pairwise_exact_equal": pairwise,
        "n_questions": int(len(merged)),
    }
    return merged, summary


def _mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(0, min(b, c) + 1)) / (2**n)
    return float(min(1.0, 2 * tail))


def _pairwise_groups(first: pd.DataFrame, second: pd.DataFrame) -> dict:
    merged = first[["id", "majority_pass"]].merge(
        second[["id", "majority_pass"]],
        on="id",
        suffixes=("_first", "_second"),
    )
    b = int((merged["majority_pass_first"] & ~merged["majority_pass_second"]).sum())
    c = int((~merged["majority_pass_first"] & merged["majority_pass_second"]).sum())
    return {
        "first_only_pass": b,
        "second_only_pass": c,
        "discordant": b + c,
        "mcnemar_exact_p": _mcnemar_exact(b, c),
    }


REPAIR_GROUPS = ("A_temp0_seed42_solverOFF", "C_cpu_temp0_seed42_solverOFF")


def main() -> None:
    # Không sửa manifest TASK 07.1 (nhóm B): đó là artifact đã hoàn tất của task trước.
    repair_report = [
        repair_manifest(run_id)
        for name in REPAIR_GROUPS
        for run_id in GROUPS[name]["runs"]
    ]

    frames = []
    summaries = {}
    for name, group in GROUPS.items():
        frame, summary = _load_group(name, group["runs"])
        if frame.empty:
            summaries[name] = summary
            print(f"[SKIP] {name}: {summary.get('error')}")
            continue
        frames.append(frame)
        summaries[name] = summary

    if not frames:
        raise SystemExit("Không có run nào hoàn tất.")

    combined = pd.concat(frames, ignore_index=True)
    combined.to_csv(
        REPORTS / "11_sampling_determinism_comparison.csv",
        index=False,
        encoding="utf-8-sig",
    )

    comparisons = {}
    available = [name for name, frame in zip(GROUPS, frames)]
    if "B_temp0.2_seed42_solverOFF" in summaries and "A_temp0_seed42_solverOFF" in summaries:
        by_name = {name: frame for name, frame in zip(GROUPS, frames)}
        comparisons["A_vs_B"] = _pairwise_groups(
            by_name["A_temp0_seed42_solverOFF"],
            by_name["B_temp0.2_seed42_solverOFF"],
        )
        if "C_cpu_temp0_seed42_solverOFF" in by_name:
            comparisons["C_vs_A"] = _pairwise_groups(
                by_name["C_cpu_temp0_seed42_solverOFF"],
                by_name["A_temp0_seed42_solverOFF"],
            )
            comparisons["C_vs_B"] = _pairwise_groups(
                by_name["C_cpu_temp0_seed42_solverOFF"],
                by_name["B_temp0.2_seed42_solverOFF"],
            )

    payload = {
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "groups": summaries,
        "comparisons": comparisons,
        "repair": repair_report,
        "available_groups": available,
    }
    (REPORTS / "_determinism_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
