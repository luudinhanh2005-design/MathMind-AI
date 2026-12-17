export const CALCULATOR_ENDPOINT = "/api/math/calculate";

export interface CalculatorApiResponse {
  status: "ok" | "unsupported" | "timeout" | "error" | string;
  question?: string;
  answer?: string;
  final_answer?: string;
  kind?: string;
  method?: string;
  exact?: boolean;
  approximation?: string;
  steps?: string[];
  verification?: Record<string, unknown>;
  timings?: Record<string, unknown>;
  reason?: string;
}

interface CalculateOptions {
  question: string;
  baseUrl: string;
  token?: string | null;
  signal?: AbortSignal;
  fetcher?: typeof fetch;
}

function errorDetail(payload: any, status: number): string {
  const detail = payload?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item: any) => item?.msg || item?.message || JSON.stringify(item))
      .join("; ");
  }
  if (detail && typeof detail === "object") return JSON.stringify(detail);
  return `Lỗi máy chủ (${status})`;
}

/**
 * Gọi Máy tính tất định ở backend (SymPy/math tools, không RAG/LLM).
 * Trả nguyên trạng thái ok/unsupported/timeout/error để UI hiển thị phù hợp.
 */
export async function calculateWithEngine({
  question,
  baseUrl,
  token,
  signal,
  fetcher = fetch,
}: CalculateOptions): Promise<CalculatorApiResponse> {
  const response = await fetcher(`${baseUrl}${CALCULATOR_ENDPOINT}`, {
    method: "POST",
    signal,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ question }),
  });
  const data = (await response.json().catch(() => ({}))) as CalculatorApiResponse;
  if (!response.ok) {
    throw new Error(errorDetail(data, response.status));
  }
  if (!data || typeof data !== "object" || typeof data.status !== "string") {
    throw new Error("Máy tính trả về dữ liệu không hợp lệ.");
  }
  return data;
}
