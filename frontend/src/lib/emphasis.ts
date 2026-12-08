/**
 * Tô đỏ các đoạn LaTeX "chỗ dễ sai" do backend đánh dấu.
 *
 * Backend trả về chuỗi con (ví dụ ``(-5)^2``) nằm trong công thức. Thay vì
 * tách chuỗi rồi render từng phần (làm hỏng KaTeX), ta bọc đoạn đó bằng
 * ``\textcolor`` để KaTeX tự tô màu khi render cả công thức.
 */

export const EMPHASIS_COLOR = "#dc2626";

function wrap(term: string): string {
  return `\\textcolor{${EMPHASIS_COLOR}}{${term}}`;
}

/** Trả về công thức đã bọc màu; giữ nguyên nếu không có `emphasis`. */
export function highlightLatex(
  tex: string,
  emphasis?: string[] | null
): string {
  if (!tex || !emphasis || emphasis.length === 0) return tex;
  let result = tex;
  for (const raw of emphasis) {
    const term = (raw || "").trim();
    if (!term) continue;
    if (result.includes(wrap(term))) continue;
    if (!result.includes(term)) continue;
    result = result.split(term).join(wrap(term));
  }
  return result;
}

/** Có đoạn nào thật sự được tô màu trong công thức không. */
export function hasEmphasis(
  tex: string,
  emphasis?: string[] | null
): boolean {
  if (!tex || !emphasis || emphasis.length === 0) return false;
  return emphasis.some((term) => (term || "").trim() && tex.includes(term.trim()));
}
