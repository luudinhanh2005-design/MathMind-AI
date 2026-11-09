"""Nhập API key vào .env mà không hiện key trên màn hình.

    python set_key.py                 # mặc định Groq
    python set_key.py --provider gemini
    python set_key.py --provider cloudflare   # hỏi cả API token lẫn Account ID

Key được nhập ẩn (getpass), chỉ ghi vào .env, không in ra đầy đủ.
"""

from __future__ import annotations

import argparse
import getpass
from pathlib import Path

from config import BASE_DIR, setup_utf8

PROVIDER_VARS = {
    "groq": "GROQ_API_KEY",
    "qwen": "DASHSCOPE_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "cloudflare": "CLOUDFLARE_API_TOKEN",
}

# Provider cần biến phụ (không bí mật) ngoài key chính.
EXTRA_VARS = {
    "cloudflare": ("CLOUDFLARE_ACCOUNT_ID", "Account ID (Cloudflare dashboard)"),
}


def mask(key: str) -> str:
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"


def set_key(
    env_path: Path,
    provider: str,
    key: str,
    extras: dict[str, str] | None = None,
) -> None:
    variable = PROVIDER_VARS[provider]
    key = key.strip()
    if not key:
        raise ValueError("Key rỗng")

    updates = {variable: key}
    updates.update({name: value for name, value in (extras or {}).items() if value})

    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    for variable_name, value in updates.items():
        replaced = False
        for index, line in enumerate(lines):
            if line.strip().startswith(f"{variable_name}="):
                lines[index] = f"{variable_name}={value}"
                replaced = True
                break
        if not replaced:
            lines.append(f"{variable_name}={value}")

    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Ghi API key vào .env")
    parser.add_argument("--provider", choices=sorted(PROVIDER_VARS), default="groq")
    parser.add_argument(
        "--env-file",
        type=Path,
        default=BASE_DIR / ".env",
        help="Đường dẫn .env (mặc định: project/.env)",
    )
    parser.add_argument(
        "--key",
        default="",
        help="Key truyền trực tiếp (không khuyến nghị: lộ trong lịch sử shell)",
    )
    parser.add_argument(
        "--account-id",
        default="",
        help="Account ID cho provider Cloudflare (nếu không truyền sẽ được hỏi)",
    )
    args = parser.parse_args()

    extras: dict[str, str] = {}
    extra = EXTRA_VARS.get(args.provider)
    if extra:
        extra_name, extra_prompt = extra
        extra_value = args.account_id or input(f"{extra_prompt}: ").strip()
        if not extra_value:
            print(f"LỖI: {extra_name} không được rỗng")
            raise SystemExit(1)
        extras[extra_name] = extra_value

    variable = PROVIDER_VARS[args.provider]
    print(f"Nhập {variable} cho provider '{args.provider}'.")
    key = args.key or getpass.getpass("Dán key (không hiện trên màn hình): ")

    try:
        set_key(args.env_file, args.provider, key, extras=extras)
    except ValueError as error:
        print(f"LỖI: {error}")
        raise SystemExit(1) from error

    print(f"Đã ghi {variable}={mask(key.strip())} vào {args.env_file}")
    for name in extras:
        print(f"Đã ghi {name} vào {args.env_file}")
    print("Kiểm tra lại bằng: python check_setup.py --llm")


if __name__ == "__main__":
    main()
