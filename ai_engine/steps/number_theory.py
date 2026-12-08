"""Builder cho nhóm số học / lý thuyết số."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    normalize_text,
    step,
)


def _solution(
    *,
    title: str,
    answer: str,
    steps: list[dict],
    conclusion: str,
) -> dict:
    return make_solution(
        topic="number_theory",
        topic_label="Số học",
        title=title,
        steps=steps,
        conclusion=conclusion,
    )


def _two_numbers(text: str) -> tuple[int, int] | None:
    match = re.search(r"(\d+)\s*(?:và|,|;|\s)\s*(\d+)", text)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def build(question: str) -> dict | None:
    text = normalize_text(question)
    lowered = text.lower()

    match = re.search(r"(?:ưcln|ucln|gcd)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", lowered)
    if not match:
        match = re.search(
            r"ước\s+chung\s+lớn\s+nhất(?:\s+của)?\s+(\d+)\s*(?:và|,)\s*(\d+)",
            lowered,
        )
    if match:
        a, b = int(match.group(1)), int(match.group(2))
        value = sp.gcd(a, b)
        return _solution(
            title="Tìm ước chung lớn nhất (ƯCLN)",
            answer=str(value),
            steps=[
                step(
                    order=1,
                    title="Xác định hai số",
                    body=f"Cần tìm ước chung lớn nhất của {a} và {b}.",
                    math=[rf"\gcd({a}, {b})"],
                    concept="Ước chung lớn nhất",
                ),
                step(
                    order=2,
                    title="Phân tích thành thừa số nguyên tố",
                    body="Phân tích mỗi số rồi lấy các thừa số chung với số mũ nhỏ nhất.",
                    math=[rf"{a} = {latex(sp.factorint(a))}", rf"{b} = {latex(sp.factorint(b))}"],
                    kind="derive",
                ),
                step(
                    order=3,
                    title="Kết luận",
                    body=f"ƯCLN({a}, {b}) = {value}.",
                    math=[rf"\gcd({a}, {b}) = {value}"],
                    kind="conclusion",
                ),
            ],
            conclusion=f"ƯCLN({a}, {b}) = {value}.",
        )

    match = re.search(r"(?:bcnn|lcm)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", lowered)
    if not match:
        match = re.search(
            r"bội\s+chung\s+nhỏ\s+nhất(?:\s+của)?\s+(\d+)\s*(?:và|,)\s*(\d+)",
            lowered,
        )
    if match:
        a, b = int(match.group(1)), int(match.group(2))
        value = sp.lcm(a, b)
        return _solution(
            title="Tìm bội chung nhỏ nhất (BCNN)",
            answer=str(value),
            steps=[
                step(
                    order=1,
                    title="Xác định hai số",
                    body=f"Cần tìm bội chung nhỏ nhất của {a} và {b}.",
                    math=[rf"\operatorname{{lcm}}({a}, {b})"],
                    concept="Bội chung nhỏ nhất",
                ),
                step(
                    order=2,
                    title="Dùng quan hệ với ƯCLN",
                    body="Với hai số dương, BCNN(a, b) = a × b : ƯCLN(a, b).",
                    math=[
                        rf"\operatorname{{lcm}}({a}, {b}) = \frac{{{a}\times {b}}}{{{sp.gcd(a, b)}}} = {value}"
                    ],
                    kind="calculate",
                ),
                step(
                    order=3,
                    title="Kết luận",
                    body=f"BCNN({a}, {b}) = {value}.",
                    kind="conclusion",
                ),
            ],
            conclusion=f"BCNN({a}, {b}) = {value}.",
        )

    match = re.search(
        r"(?:phân\s+tích|thừa\s+số\s+nguyên\s+tố)\D*(\d+)", lowered
    )
    if match:
        n = int(match.group(1))
        if n < 2 or n > 10**9:
            return None
        factors = sp.factorint(n)
        parts = [
            f"{prime}^{power}" if power > 1 else str(prime)
            for prime, power in sorted(factors.items())
        ]
        expression = " × ".join(parts)
        return _solution(
            title="Phân tích ra thừa số nguyên tố",
            answer=expression,
            steps=[
                step(
                    order=1,
                    title="Xác định số cần phân tích",
                    body=f"Phân tích số {n} thành tích các thừa số nguyên tố.",
                    math=[str(n)],
                    concept="Thừa số nguyên tố",
                ),
                step(
                    order=2,
                    title="Chia lần lượt cho các số nguyên tố",
                    body="Chia từ 2, 3, 5, 7... đến khi thương bằng 1.",
                    math=[rf"{n} = {expression}"],
                    kind="calculate",
                ),
                step(
                    order=3,
                    title="Kết luận",
                    body=f"{n} = {expression}.",
                    kind="conclusion",
                ),
            ],
            conclusion=f"{n} = {expression}.",
        )

    match = re.search(
        r"(?:kiểm\s+tra\s+)?(\d+)\s+(?:có\s+phải\s+)?(?:là\s+)?số\s+nguyên\s+tố",
        lowered,
    )
    if match:
        n = int(match.group(1))
        if n > 10**12:
            return None
        is_prime = bool(sp.isprime(n))
        return _solution(
            title="Kiểm tra số nguyên tố",
            answer="có" if is_prime else "không",
            steps=[
                step(
                    order=1,
                    title="Nhắc lại định nghĩa",
                    body="Số nguyên tố là số lớn hơn 1 và chỉ có hai ước là 1 và chính nó.",
                    concept="Số nguyên tố",
                ),
                step(
                    order=2,
                    title="Kiểm tra ước",
                    body=f"Thử chia {n} cho các số nguyên tố không vượt quá căn bậc hai của nó.",
                    kind="derive",
                ),
                step(
                    order=3,
                    title="Kết luận",
                    body=f"{n} {'là' if is_prime else 'không là'} số nguyên tố.",
                    kind="conclusion",
                ),
            ],
            conclusion=f"{n} {'là' if is_prime else 'không là'} số nguyên tố.",
        )

    match = re.search(
        r"(\d+)\s*\^\s*(\d+)\s*(?:mod|chia\s+lấy\s+dư\s+cho)\s*(\d+)", lowered
    )
    if match:
        base, exponent, modulus = (int(match.group(i)) for i in (1, 2, 3))
        if modulus == 0:
            return None
        value = pow(base, exponent, modulus)
        return _solution(
            title="Tính luỹ thừa theo môđun",
            answer=str(value),
            steps=[
                step(
                    order=1,
                    title="Xác định bài toán",
                    body=f"Tìm số dư của {base}^{exponent} khi chia cho {modulus}.",
                    math=[rf"{base}^{{{exponent}}} \bmod {modulus}"],
                    concept="Đồng dư",
                ),
                step(
                    order=2,
                    title="Rút gọn theo môđun",
                    body="Dùng luỹ thừa nhanh và phép chia lấy dư ở từng bước.",
                    math=[rf"{base}^{{{exponent}}} \equiv {value} \pmod{{{modulus}}}"],
                    kind="calculate",
                ),
                step(
                    order=3,
                    title="Kết luận",
                    body=f"Số dư là {value}.",
                    kind="conclusion",
                ),
            ],
            conclusion=f"{base}^{exponent} chia {modulus} dư {value}.",
        )

    match = re.search(r"(\d+)\s+(?:có\s+)?chia\s+hết\s+cho\s+(\d+)\s*(?:không|\\?)?", lowered)
    if match:
        a, b = int(match.group(1)), int(match.group(2))
        if b == 0:
            return None
        value = a % b == 0
        return _solution(
            title="Kiểm tra chia hết",
            answer="có" if value else "không",
            steps=[
                step(
                    order=1,
                    title="Thực hiện phép chia",
                    body=f"Chia {a} cho {b} và kiểm tra số dư.",
                    math=[rf"{a} = {b}\times {a // b} + {a % b}"],
                    concept="Chia hết",
                ),
                step(
                    order=2,
                    title="Kết luận",
                    body=(
                        f"{a} chia hết cho {b} vì số dư bằng 0."
                        if value
                        else f"{a} không chia hết cho {b} vì số dư bằng {a % b}."
                    ),
                    kind="conclusion",
                ),
            ],
            conclusion=(
                f"{a} chia hết cho {b}."
                if value
                else f"{a} không chia hết cho {b} (dư {a % b})."
            ),
        )

    match = re.search(r"(?:có\s+bao\s+nhiêu\s+)?ước\s+(?:số\s+)?(?:của\s+)?(\d+)", lowered)
    if match:
        n = int(match.group(1))
        if n < 1 or n > 10**9:
            return None
        factors = sp.factorint(n)
        count = 1
        for power in factors.values():
            count *= power + 1
        return _solution(
            title="Đếm số ước",
            answer=str(count),
            steps=[
                step(
                    order=1,
                    title="Phân tích ra thừa số nguyên tố",
                    body=f"Viết {n} dưới dạng tích các luỹ thừa nguyên tố.",
                    math=[rf"{n} = {latex(sp.factorint(n))}"],
                    concept="Số ước",
                ),
                step(
                    order=2,
                    title="Áp dụng công thức",
                    body="Nếu n = p₁^a₁·p₂^a₂·... thì số ước là (a₁+1)(a₂+1)...",
                    math=[rf"\tau({n}) = {count}"],
                    kind="calculate",
                ),
                step(
                    order=3,
                    title="Kết luận",
                    body=f"{n} có {count} ước dương.",
                    kind="conclusion",
                ),
            ],
            conclusion=f"{n} có {count} ước dương.",
        )

    return None
