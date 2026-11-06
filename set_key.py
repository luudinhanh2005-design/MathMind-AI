"""Nhập API key vào .env mà không hiện key trên màn hình.

    python set_key.py                 # mặc định Groq
    python set_key.py --provider qwen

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
}


def mask(key: str) -> str:
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"


def set_key(env_path: Path, provider: str, key: str) -> None:
    variable = PROVIDER_VARS[provider]
    key = key.strip()
    if not key:
        raise ValueError("Key rỗng")

    lines: list[str] = []
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()

    replaced = False
    for index, line in enumerate(lines):
        if line.strip().startswith(f"{variable}="):
            lines[index] = f"{variable}={key}"
            replaced = True
            break
    if not replaced:
        lines.append(f"{variable}={key}")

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
    args = parser.parse_args()

    variable = PROVIDER_VARS[args.provider]
    print(f"Nhập {variable} cho provider '{args.provider}'.")
    key = args.key or getpass.getpass("Dán key (không hiện trên màn hình): ")

    try:
        set_key(args.env_file, args.provider, key)
    except ValueError as error:
        print(f"LỖI: {error}")
        raise SystemExit(1) from error

    print(f"Đã ghi {variable}={mask(key.strip())} vào {args.env_file}")
    print("Kiểm tra lại bằng: python check_setup.py --llm")


if __name__ == "__main__":
    main()
