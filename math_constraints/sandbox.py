"""Sandbox tính toán nặng: worker process + timeout + complexity gate.

Lý do tồn tại: ``sympy.simplify``/``solveset`` có thể treo vài giây trên biểu
thức xấu. Windows không có ``signal.alarm`` nên ta dùng một **worker thường
trực** (subprocess) giao tiếp JSON qua stdin/stdout:

- Mỗi request có timeout; quá hạn → kill worker, ném ``BudgetExceeded``.
- Trước khi gửi, chặn biểu thức quá phức tạp (complexity gate).
- Nếu không tạo được worker (môi trường hạn chế) → chạy inline với gate,
  không bao giờ để exception thoát ra ngoài pipeline.
- Cache LRU 128 kết quả theo ``(kind, payload)``.

Module **không** tạo worker lúc import; gọi ``warmup()`` khi khởi động app.
"""

from __future__ import annotations

import atexit
import json
import logging
import os
import queue
import subprocess
import sys
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_MAX_OPERATIONS = 200
_MAX_POWERS = 40
_MAX_TEXT_LENGTH = 6000
_CACHE_SIZE = 128
_STARTUP_TIMEOUT = 20.0

_REPO_ROOT = Path(__file__).resolve().parents[1]


class SandboxError(RuntimeError):
    """Lỗi chung của sandbox."""


class BudgetExceeded(SandboxError):
    """Tác vụ vượt quá ngân sách thời gian hoặc độ phức tạp."""


class SandboxUnavailable(SandboxError):
    """Không khởi tạo được worker process."""


# ---------------------------------------------------------------------------
# Phía worker
# ---------------------------------------------------------------------------


def _json_safe(value: Any) -> Any:
    """Chuyển giá trị (có thể là SymPy) về dạng JSON-serializable."""

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    return str(value)


def _result_to_dict(result: Any) -> dict[str, Any]:
    return {
        "rule_id": getattr(result, "rule_id", ""),
        "status": getattr(getattr(result, "status", None), "value", "UNKNOWN"),
        "message": getattr(result, "message", ""),
        "offending_value": _json_safe(getattr(result, "offending_value", None)),
        "source": getattr(result, "source", ""),
    }


def _report_to_dicts(report: Any) -> list[dict[str, Any]]:
    return [_result_to_dict(item) for item in getattr(report, "results", [])]


def _dispatch(kind: str, payload: dict[str, Any]) -> Any:
    """Xử lý một tác vụ trong worker. Chỉ trả dữ liệu JSON-serializable."""

    if kind == "ping":
        import sympy  # noqa: F401 - nạp sẵn
        import math_constraints  # noqa: F401 - nạp sẵn

        return "pong"

    if kind == "sleep":
        import time

        seconds = min(max(float(payload.get("seconds", 0)), 0.0), 5.0)
        time.sleep(seconds)
        return "slept"

    if kind == "missing_roots":
        import math_constraints.completeness as completeness

        previous = completeness.CMP_ENABLED
        completeness.CMP_ENABLED = bool(payload.get("cmp", True))
        try:
            result = completeness.check_missing_roots(
                str(payload.get("question", "")),
                str(payload.get("answer", "")),
            )
        finally:
            completeness.CMP_ENABLED = previous
        return [_result_to_dict(result)] if result is not None else []

    if kind == "roots":
        from math_constraints.roots import check_roots

        roots = [str(item) for item in payload.get("roots") or []]
        return [
            _result_to_dict(item)
            for item in check_roots(str(payload.get("question", "")), roots)
        ]

    if kind == "answer":
        from math_constraints.answer_extractor import (
            needs_extraction,
            normalize_answer,
        )
        from math_constraints.domain import check_answer
        from math_constraints.status import unknown_result

        raw_answer = str(payload.get("answer", ""))
        answer_text = raw_answer
        if needs_extraction(raw_answer):
            normalized = normalize_answer(raw_answer)
            if normalized["success"]:
                answer_text = normalized["normalized"]
            else:
                # Đầu ra LLM có \boxed{...}/\in/... nhưng không bóc được: trả
                # UNKNOWN thay vì âm thầm fallback (dễ chấm oan như \pm 2).
                return [
                    _result_to_dict(
                        unknown_result(
                            "EXT-00",
                            "Không bóc được đáp án từ đầu ra LLM; bỏ qua kiểm tra giá trị.",
                        )
                    )
                ]
        report = check_answer(str(payload.get("question", "")), answer_text)
        return _report_to_dicts(report)

    if kind == "steps":
        from math_constraints.step_verifier import check_solution_steps

        return [
            _result_to_dict(item)
            for item in check_solution_steps(
                str(payload.get("solution", "")),
                payload.get("variable") or None,
            )
        ]

    if kind == "solid_steps":
        from math_constraints.solid_steps import check_solid_steps

        return [
            _result_to_dict(item)
            for item in check_solid_steps(
                str(payload.get("question", "")),
                str(payload.get("solution", "")),
            )
        ]

    if kind == "solveset":
        import sympy as sp

        from math_constraints.parser import parse_expression

        expression = parse_expression(str(payload.get("expr", "")))
        variable = str(payload.get("var", "x"))
        if expression is None:
            return None
        symbol = sp.Symbol(variable)
        try:
            solution = sp.solveset(expression, symbol, domain=sp.S.Reals)
        except Exception:  # noqa: BLE001
            return None
        return sp.sstr(solution)

    if kind == "calculator":
        from ai_engine.math_tools.calculator import calculate_inline

        return calculate_inline(str(payload.get("question", "")))

    raise SandboxError(f"kind không hỗ trợ: {kind!r}")


def _worker_main() -> None:
    """Vòng lặp chính của worker; chạy trong subprocess riêng."""

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            result = _dispatch(
                str(request.get("kind", "")), request.get("payload") or {}
            )
            response = {"ok": True, "result": result}
        except Exception as exc:  # noqa: BLE001 - trả lỗi thay vì chết im lặng
            response = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
        sys.stdout.flush()


# ---------------------------------------------------------------------------
# Phía tiến trình cha
# ---------------------------------------------------------------------------


_process: subprocess.Popen | None = None
_responses: queue.Queue[str | None] | None = None
_lock = threading.RLock()
_cache: "OrderedDict[tuple[str, str], Any]" = OrderedDict()


def _worker_command() -> list[str]:
    return [
        sys.executable,
        "-u",
        "-c",
        "from math_constraints.sandbox import _worker_main; _worker_main()",
    ]


def _worker_env() -> dict[str, str]:
    environment = dict(os.environ)
    environment["PYTHONIOENCODING"] = "utf-8"
    existing = environment.get("PYTHONPATH", "")
    parts = [str(_REPO_ROOT)] + ([existing] if existing else [])
    environment["PYTHONPATH"] = os.pathsep.join(parts)
    return environment


def _start_worker() -> None:
    global _process, _responses

    try:
        process = subprocess.Popen(
            _worker_command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=str(_REPO_ROOT),
            env=_worker_env(),
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
    except Exception as exc:  # noqa: BLE001
        raise SandboxUnavailable(str(exc)) from exc

    responses: queue.Queue[str | None] = queue.Queue()

    def _read() -> None:
        assert process.stdout is not None
        for line in process.stdout:
            responses.put(line)
        responses.put(None)

    threading.Thread(target=_read, name="math-constraints-sandbox", daemon=True).start()
    _process = process
    _responses = responses

    # Bắt tay: đợi import SymPy xong trước khi tính giờ từng tác vụ.
    try:
        _exchange({"kind": "ping", "payload": {}}, _STARTUP_TIMEOUT)
    except Exception as exc:  # noqa: BLE001
        _stop_worker()
        raise SandboxUnavailable(f"worker không sẵn sàng: {exc}") from exc


def _stop_worker() -> None:
    global _process, _responses

    process = _process
    _process = None
    _responses = None
    if process is None:
        return
    try:
        if process.stdin is not None:
            process.stdin.close()
    except Exception:  # noqa: BLE001
        pass
    try:
        process.terminate()
        process.wait(timeout=2)
    except Exception:  # noqa: BLE001
        try:
            process.kill()
        except Exception:  # noqa: BLE001
            pass


def _ensure_worker() -> None:
    if _process is not None and _process.poll() is None:
        return
    _stop_worker()
    _start_worker()


def _exchange(request: dict[str, Any], timeout: float) -> Any:
    assert _process is not None and _process.stdin is not None
    assert _responses is not None
    line = json.dumps(request, ensure_ascii=False)
    try:
        _process.stdin.write(line + "\n")
        _process.stdin.flush()
    except Exception as exc:  # noqa: BLE001
        raise SandboxUnavailable(f"không gửi được tác vụ: {exc}") from exc

    try:
        response_line = _responses.get(timeout=timeout)
    except queue.Empty as exc:
        raise BudgetExceeded(f"tác vụ vượt quá {timeout:g}s") from exc

    if response_line is None:
        raise SandboxUnavailable("worker đã dừng bất thường")

    try:
        response = json.loads(response_line)
    except json.JSONDecodeError as exc:
        raise SandboxUnavailable("phản hồi worker không hợp lệ") from exc
    if not response.get("ok"):
        raise SandboxError(str(response.get("error", "lỗi worker")))
    return response.get("result")


def _complexity_gate(kind: str, payload: dict[str, Any]) -> None:
    text = json.dumps(payload, ensure_ascii=False)
    if len(text) > _MAX_TEXT_LENGTH:
        raise BudgetExceeded("đầu vào quá dài")

    expression_text = payload.get("expr")
    if not isinstance(expression_text, str) or not expression_text.strip():
        return
    try:
        import sympy as sp

        from .parser import parse_expression

        expression = parse_expression(expression_text)
        if expression is None:
            return
        if sp.count_ops(expression) > _MAX_OPERATIONS:
            raise BudgetExceeded("biểu thức quá nhiều phép toán")
        if len(expression.atoms(sp.Pow)) > _MAX_POWERS:
            raise BudgetExceeded("biểu thức quá nhiều lũy thừa")
    except BudgetExceeded:
        raise
    except Exception:  # noqa: BLE001 - không chặn oan khi parse lỗi
        return


def _cache_key(kind: str, payload: dict[str, Any]) -> tuple[str, str]:
    return kind, json.dumps(payload, sort_keys=True, ensure_ascii=False)


def _remember(key: tuple[str, str], value: Any) -> Any:
    _cache[key] = value
    _cache.move_to_end(key)
    while len(_cache) > _CACHE_SIZE:
        _cache.popitem(last=False)
    return value


def run_with_budget(
    kind: str,
    payload: dict[str, Any],
    timeout: float = 1.5,
    *,
    allow_inline: bool = True,
    use_cache: bool = True,
) -> Any:
    """Chạy tác vụ ``kind`` trong worker; quá ``timeout`` → ``BudgetExceeded``."""

    _complexity_gate(kind, payload)
    cacheable = use_cache and kind not in {"ping", "sleep"}
    key = _cache_key(kind, payload)
    with _lock:
        if cacheable and key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
        try:
            _ensure_worker()
            assert _responses is not None
            result = _exchange({"kind": kind, "payload": payload}, timeout)
        except BudgetExceeded:
            _stop_worker()
            raise
        except SandboxUnavailable as exc:
            _stop_worker()
            if not allow_inline:
                raise
            logger.warning("sandbox không dùng được, chạy inline: %s", exc)
            result = _dispatch(kind, payload)
        return _remember(key, result) if cacheable else result


def warmup() -> None:
    """Khởi động worker và nạp sẵn SymPy (gọi lúc app startup)."""

    try:
        run_with_budget("ping", {}, timeout=_STARTUP_TIMEOUT)
    except Exception as exc:  # noqa: BLE001 - warmup lỗi không được làm hỏng app
        logger.warning("warmup sandbox thất bại: %s", exc)


def shutdown() -> None:
    with _lock:
        _stop_worker()
        _cache.clear()


atexit.register(shutdown)
