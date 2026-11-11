/** Chuẩn hoá text từ ngân hàng/LLM để MathText render được công thức.

 * Đáp án trong ngân hàng thường là LaTeX trần (\frac{1}{2}) không có dấu $.
 */
const VIETNAMESE_RE = /[àáâãèéêìíòóôõùúýăđĩũơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]/i;
const MATH_HINT_RE = /\\[a-zA-Z]+|[\^_]/;

export function withMath(text: string): string {
  const value = String(text ?? "").trim();
  if (!value) return "";
  if (value.includes("$")) return value;
  // Khối \begin{align*}...\end{align*} do MathText tự bắt, không bọc lại.
  if (value.includes("\\begin{")) return value;
  // Câu văn tiếng Việt: để nguyên, tránh nhét cả đoạn vào math mode.
  if (VIETNAMESE_RE.test(value)) return value;
  if (MATH_HINT_RE.test(value)) return `$${value}$`;
  return value;
}

export function formatDuration(ms: number): string {
  const totalSeconds = Math.max(0, Math.round(ms / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  if (minutes === 0) return `${seconds}s`;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}
