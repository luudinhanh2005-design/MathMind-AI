"""Cloud fallback policy and provider-availability checks.

No cloud request is made.  The script records which providers have keys
(boolean only, never the key), exercises the fallback decision matrix, and
verifies the local_only invariant in update_runtime_settings.

Usage:
  python cloud_fallback_test.py
"""
from __future__ import annotations

import dataclasses
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai_engine.llm import cloud_fallback  # noqa: E402
from ai_engine.settings import (  # noqa: E402
    get_settings,
    reset_settings_cache,
    update_runtime_settings,
)

DATA = ROOT / "reports/full_system_test/data"
OUT = DATA / "cloud_fallback_results.json"
SETTINGS_FILE = ROOT / "data/settings/ai_runtime.json"


def decide_case(name, base, reason="low_confidence", local_attempts=1,
                user_confirmed=True, local_server_error=False, **overrides):
    settings = dataclasses.replace(base, **overrides)
    decision = cloud_fallback.decide(
        reason=reason,
        local_attempts=local_attempts,
        user_confirmed=user_confirmed,
        local_server_error=local_server_error,
        settings=settings,
    )
    return {"case": name, **decision.to_dict()}


def real_cloud_smoke(base) -> dict:
    """One tiny, user-confirmed cloud call to prove the fallback path works."""
    settings = dataclasses.replace(
        base, ai_mode="local_first", cloud_fallback_enabled=True,
        cloud_fallback_require_confirmation=False)
    decision = cloud_fallback.decide(
        reason="verification_failed", local_attempts=1, user_confirmed=True,
        settings=settings)
    if not decision.allowed:
        return {"attempted": False, "reason": decision.reason,
                "detail": decision.detail}
    started = time.perf_counter()
    try:
        result = cloud_fallback.generate(
            [{"role": "user", "content": "What is 2+2? Answer with one number."}],
            decision=decision, temperature=0.0, max_tokens=16, use_cache=False)
        text = str(getattr(result, "text", "") or "")
        return {
            "attempted": True,
            "ok": True,
            "provider": getattr(result, "provider", ""),
            "model": getattr(result, "model", ""),
            "latency_s": round(time.perf_counter() - started, 2),
            "content": text[:120],
        }
    except Exception as exc:  # noqa: BLE001
        message = f"{type(exc).__name__}: {exc}"
        for name in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY",
                     "MISTRAL_API_KEY", "CLOUDFLARE_API_KEY", "QWEN_API_KEY"):
            value = os.getenv(name)
            if value:
                message = message.replace(value, "***")
        return {"attempted": True, "ok": False,
                "latency_s": round(time.perf_counter() - started, 2),
                "error": message[:400]}


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--real", action="store_true",
                        help="make one tiny cloud call through the fallback path")
    args = parser.parse_args()
    status = cloud_fallback.provider_status()
    configured = [item["provider"] for item in status if item["configured"]]
    base = get_settings()

    decisions = [
        decide_case("local_only_blocks_cloud", base, ai_mode="local_only",
                    cloud_fallback_enabled=True),
        decide_case("mode_cloud_fallback_disabled", base,
                    ai_mode="cloud_fallback_disabled", cloud_fallback_enabled=True),
        decide_case("fallback_disabled_flag", base, ai_mode="local_first",
                    cloud_fallback_enabled=False),
        decide_case("local_server_error_blocked_by_policy", base,
                    reason="local_server_error", local_server_error=True,
                    ai_mode="local_first", cloud_fallback_enabled=True,
                    cloud_fallback_on_local_server_error=False),
        decide_case("no_local_attempt", base, local_attempts=0,
                    ai_mode="local_first", cloud_fallback_enabled=True),
    ]
    # local_attempts=0 case needs its own call
    decision = cloud_fallback.decide(reason="low_confidence", local_attempts=0,
                                     user_confirmed=True,
                                     settings=dataclasses.replace(
                                         base, ai_mode="local_first",
                                         cloud_fallback_enabled=True))
    decisions.append({"case": "local_not_tried", **decision.to_dict()})

    # If providers are configured, confirmation should gate the call.
    if configured:
        decisions.append(decide_case(
            "confirmation_required", base, user_confirmed=False,
            ai_mode="local_first", cloud_fallback_enabled=True,
            cloud_fallback_require_confirmation=True))
        decisions.append(decide_case(
            "allowed_when_confirmed", base,
            ai_mode="local_first", cloud_fallback_enabled=True,
            cloud_fallback_require_confirmation=False))

    # local_only invariant in the runtime-settings writer.
    backup = SETTINGS_FILE.read_text(encoding="utf-8") if SETTINGS_FILE.exists() else None
    old_env = {key: os.environ.get(key) for key in
               ("AI_MODE", "CLOUD_FALLBACK_ENABLED")}
    invariant = {}
    try:
        changed = update_runtime_settings({"ai_mode": "local_only",
                                           "cloud_fallback_enabled": True})
        invariant = {
            "changed_keys": changed,
            "cloud_fallback_enabled_env": os.environ.get("CLOUD_FALLBACK_ENABLED"),
            "ai_mode_env": os.environ.get("AI_MODE"),
            "forced_off": os.environ.get("CLOUD_FALLBACK_ENABLED") == "0",
            "local_only_settings": get_settings().local_only,
        }
    finally:
        if backup is None:
            if SETTINGS_FILE.exists():
                SETTINGS_FILE.unlink()
        else:
            SETTINGS_FILE.write_text(backup, encoding="utf-8")
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        reset_settings_cache()

    # local_only must also be enforced inside generate(), even if a caller
    # fabricates an allowed-looking decision.
    local_decision = cloud_fallback.decide(
        reason="low_confidence", local_attempts=1, user_confirmed=True,
        settings=dataclasses.replace(base, ai_mode="local_only",
                                     cloud_fallback_enabled=True))
    try:
        cloud_fallback.generate(
            [{"role": "user", "content": "ping"}], decision=local_decision,
            max_tokens=1, use_cache=False)
        local_only_generate_denied = False
    except PermissionError:
        local_only_generate_denied = True
    except Exception:
        local_only_generate_denied = False

    summary = {
        "ai_mode": base.ai_mode,
        "cloud_fallback_enabled": base.cloud_fallback_enabled,
        "require_confirmation": base.cloud_fallback_require_confirmation,
        "on_local_server_error": base.cloud_fallback_on_local_server_error,
        "configured_providers": configured,
        "provider_status": status,
        "decision_matrix": decisions,
        "local_only_invariant": invariant,
        "local_only_generate_denied": local_only_generate_denied,
        "real_cloud_call": (
            real_cloud_smoke(base) if args.real else
            {
                "status": "NOT_EXERCISED" if configured else "BLOCKED",
                "detail": (
                    "Cloud provider keys are configured; run with --real for one "
                    "tiny confirmed cloud call."
                    if configured else
                    "No cloud provider API key is configured; a real cloud "
                    "response cannot be validated."
                ),
            }
        ),
        "secrets_exposed": any(
            set(item) - {"provider", "configured", "model"} for item in status
        ),
    }
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
