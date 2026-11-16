/**
 * Tách văn bản có LaTeX (thường do LLM sinh) thành các dòng để render bằng KaTeX.
 *
 * Vì sao không cắt theo "\n" trước: `\begin{align*}...\end{align*}`, `$$...$$`,
 * `\[...\]` có thể trải nhiều dòng. Cắt dòng trước sẽ khiến regex không bao giờ
 * khớp cặp mở/đóng, LaTeX bị in ra dạng chữ thường (lỗi thường gặp với
 * `align*` của Qwen).
 */

export type MathSegment =
  | { kind: "display"; expr: string }
  | { kind: "inline"; expr: string }
  | { kind: "text"; text: string };

/** Một dòng hiển thị: hoặc chỉ có 1 khối display, hoặc text + inline xen kẽ. */
export type MathLine = MathSegment[];

/** Khối toán chiếm nguyên dòng (có thể nhiều dòng). */
const DISPLAY_SPLIT =
  /(\$\$[\s\S]*?\$\$|\\\[[\s\S]*?\\\]|\\begin\{[a-zA-Z0-9*]+\}[\s\S]*?\\end\{[a-zA-Z0-9*]+\})/g;

/** Công thức nằm trong một dòng văn bản. */
const INLINE_SPLIT = /(\$[^$\n]*\$|\\\([\s\S]*?\\\))/g;

const ENV_BEGIN = /\\begin\{[a-zA-Z0-9*]+\}/g;
const ENV_END = /\\end\{[a-zA-Z0-9*]+\}/g;

function countOccurrences(text: string, token: string): number {
  if (!token) return 0;
  let count = 0;
  let index = text.indexOf(token);
  while (index !== -1) {
    count += 1;
    index = text.indexOf(token, index + token.length);
  }
  return count;
}

/** Bỏ delimiter ngoài cùng; khối `\begin{...}...\end{...}` giữ nguyên. */
export function stripDelimiters(part: string): string {
  const value = part.trim();
  if (value.startsWith("$$") && value.endsWith("$$") && value.length >= 4) {
    return value.slice(2, -2).trim();
  }
  if (value.startsWith("\\[") && value.endsWith("\\]") && value.length >= 4) {
    return value.slice(2, -2).trim();
  }
  if (value.startsWith("\\(") && value.endsWith("\\)") && value.length >= 4) {
    return value.slice(2, -2).trim();
  }
  if (value.startsWith("$") && value.endsWith("$") && value.length >= 2) {
    return value.slice(1, -1);
  }
  return value;
}

/** Model bị cắt token giữa `\begin{align*}` -> tự đóng để KaTeX vẫn render. */
function closeDanglingEnvironments(text: string): string {
  const stack: string[] = [];
  const pattern = /\\(begin|end)\{([a-zA-Z0-9*]+)\}/g;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(text)) !== null) {
    if (match[1] === "begin") {
      stack.push(match[2]);
    } else {
      const index = stack.lastIndexOf(match[2]);
      if (index >= 0) stack.splice(index, 1);
    }
  }
  let result = text;
  while (stack.length > 0) {
    result += `\\end{${stack.pop()}}`;
  }
  return result;
}

/** Tự đóng `$$` / `\[` nếu output bị cắt giữa công thức. */
function closeDanglingDelimiters(text: string): string {
  let result = text;
  if (countOccurrences(result, "$$") % 2 === 1) {
    result += "$$";
  }
  if (countOccurrences(result, "\\[") > countOccurrences(result, "\\]")) {
    result += "\\]";
  }
  return result;
}

function parseInlineLine(line: string): MathLine {
  const segments: MathSegment[] = [];
  line.split(INLINE_SPLIT).forEach((part, index) => {
    if (!part) return;
    if (index % 2 === 1) {
      segments.push({ kind: "inline", expr: stripDelimiters(part) });
    } else {
      segments.push({ kind: "text", text: part });
    }
  });
  return segments.length > 0 ? segments : [{ kind: "text", text: "" }];
}

/**
 * Phân tích toàn bộ văn bản thành các dòng.
 * Khối display được tách trước (trên văn bản đầy đủ), sau đó phần chữ còn lại
 * mới tách dòng / inline — nhờ vậy `align*` nhiều dòng vẫn nguyên vẹn.
 */
export function parseMathLines(input: string): MathLine[] {
  if (!input) return [];
  const normalized = input.replace(/\r\n?/g, "\n");
  const text = closeDanglingDelimiters(closeDanglingEnvironments(normalized));
  const parts = text.split(DISPLAY_SPLIT);
  const lines: MathLine[] = [];

  parts.forEach((part, index) => {
    if (!part) return;
    // split() với 1 capturing group: phần tử lẻ là công thức display
    if (index % 2 === 1) {
      lines.push([{ kind: "display", expr: stripDelimiters(part) }]);
      return;
    }
    const rawLines = part.split("\n");
    rawLines.forEach((raw, lineIndex) => {
      // Bỏ dòng rỗng ở biên giáp khối display để không sinh khoảng trắng đôi.
      const atStart = lineIndex === 0 && index > 0;
      const atEnd = lineIndex === rawLines.length - 1 && index < parts.length - 1;
      if ((atStart || atEnd) && raw.trim() === "") return;
      lines.push(parseInlineLine(raw));
    });
  });

  return lines;
}

/**
 * Khi đang stream: giữ lại phần đã hoàn chỉnh, ẩn phần LaTeX còn dở
 * (tránh nhấp nháy `\begin{align*}` thô trên màn hình).
 */
export function splitPendingMath(input: string): { settled: string; pending: string } {
  const text = input.replace(/\r\n?/g, "\n");
  let settled = text;

  const beginCount = () => (settled.match(ENV_BEGIN) || []).length;
  const endCount = () => (settled.match(ENV_END) || []).length;
  while (beginCount() > endCount()) {
    const at = settled.lastIndexOf("\\begin{");
    if (at < 0) break;
    settled = settled.slice(0, at);
  }

  while (countOccurrences(settled, "$$") % 2 === 1) {
    const at = settled.lastIndexOf("$$");
    if (at < 0) break;
    settled = settled.slice(0, at);
  }

  if (countOccurrences(settled, "\\[") > countOccurrences(settled, "\\]")) {
    const at = settled.lastIndexOf("\\[");
    if (at >= 0) settled = settled.slice(0, at);
  }

  if (countOccurrences(settled, "$") % 2 === 1) {
    const at = settled.lastIndexOf("$");
    if (at >= 0) settled = settled.slice(0, at);
  }

  return { settled, pending: text.slice(settled.length) };
}
