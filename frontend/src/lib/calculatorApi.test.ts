import { describe, expect, it, vi } from "vitest";
import { CALCULATOR_ENDPOINT, calculateWithEngine } from "./calculatorApi";

function jsonResponse(body: unknown, ok = true, status = 200): Response {
  return {
    ok,
    status,
    json: async () => body,
  } as Response;
}

describe("calculatorApi", () => {
  it("gửi đúng biểu thức tới endpoint tất định, không gửi cấu hình RAG/LLM", async () => {
    const fetcher = vi.fn(async () =>
      jsonResponse({
        status: "ok",
        answer: "14",
        final_answer: "14",
        exact: true,
        method: "sympy_exact",
      })
    ) as unknown as typeof fetch;

    const result = await calculateWithEngine({
      question: "2 + 3 * 4",
      baseUrl: "http://localhost:8000",
      token: "tok",
      fetcher,
    });

    expect(result).toMatchObject({ status: "ok", answer: "14", exact: true });
    expect(fetcher).toHaveBeenCalledTimes(1);
    const [url, init] = (fetcher as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe(`http://localhost:8000${CALCULATOR_ENDPOINT}`);
    expect(CALCULATOR_ENDPOINT).toBe("/api/math/calculate");
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({ question: "2 + 3 * 4" });
    expect(init.headers).toMatchObject({ Authorization: "Bearer tok" });
  });

  it("trả trạng thái unsupported để giao diện báo chưa hỗ trợ, không tự gọi AI", async () => {
    const fetcher = vi.fn(async () =>
      jsonResponse({
        status: "unsupported",
        answer: "",
        reason: "Máy tính chưa hỗ trợ dạng này.",
      })
    ) as unknown as typeof fetch;

    const result = await calculateWithEngine({
      question: "Một bài toán lời văn dài",
      baseUrl: "",
      fetcher,
    });

    expect(result.status).toBe("unsupported");
    expect(result.reason).toContain("chưa hỗ trợ");
  });

  it("báo lỗi rõ ràng khi backend trả lỗi HTTP", async () => {
    const fetcher = vi.fn(async () =>
      jsonResponse({ detail: [{ msg: "Đề quá dài" }] }, false, 422)
    ) as unknown as typeof fetch;

    await expect(
      calculateWithEngine({ question: "x", baseUrl: "", fetcher })
    ).rejects.toThrow("Đề quá dài");
  });
});
