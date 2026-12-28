import { describe, expect, it } from "vitest";
import { parseMathLines, splitPendingMath, stripDelimiters, stripDiagramCode } from "./mathText";

function displayExpressions(text: string): string[] {
  return parseMathLines(text)
    .filter((line) => line.length === 1 && line[0].kind === "display")
    .map((line) => (line[0] as { kind: "display"; expr: string }).expr);
}

function textOnly(text: string): string {
  return parseMathLines(text)
    .flat()
    .filter((segment) => segment.kind === "text")
    .map((segment) => (segment as { kind: "text"; text: string }).text)
    .join("\n");
}

describe("parseMathLines", () => {
  it("render khối align* nhiều dòng thành một display duy nhất", () => {
    const text = [
      "Ta có:",
      "\\begin{align*}",
      "4a - 2b + c &= 13, \\\\",
      "a + b + c &= -2.",
      "\\end{align*}",
      "Vậy xong.",
    ].join("\n");

    const displays = displayExpressions(text);
    expect(displays).toHaveLength(1);
    expect(displays[0]).toContain("4a - 2b + c &= 13");
    expect(displays[0]).toContain("a + b + c &= -2.");
    // Không còn LaTeX thô lọt ra phần chữ
    expect(textOnly(text)).not.toContain("\\begin");
    expect(textOnly(text)).not.toContain("\\end");
  });

  it("render $$...$$ nhiều dòng", () => {
    const text = "Đặt\n$$\nx^2 - 5x + 6 = 0\n$$\nKhi đó";
    const displays = displayExpressions(text);
    expect(displays).toHaveLength(1);
    expect(displays[0]).toContain("x^2 - 5x + 6 = 0");
    expect(textOnly(text)).not.toContain("$$");
  });

  it("render \\[...\\] nhiều dòng", () => {
    const displays = displayExpressions("Ta có\n\\[\na = b + c\n\\]\nxong");
    expect(displays).toHaveLength(1);
    expect(displays[0]).toBe("a = b + c");
  });

  it("giữ công thức inline trong câu", () => {
    const lines = parseMathLines("Cho $x>0$ và $y>0$.");
    expect(lines).toHaveLength(1);
    expect(lines[0].map((segment) => segment.kind)).toEqual([
      "text",
      "inline",
      "text",
      "inline",
      "text",
    ]);
  });

  it("tách chữ nằm ngay sau \\end{align*} thành dòng riêng", () => {
    const text = "\\begin{align*}a &= 1\\end{align*}Do đó a = 1.";
    const lines = parseMathLines(text);
    expect(displayExpressions(text)).toHaveLength(1);
    const last = lines[lines.length - 1];
    expect(last).toHaveLength(1);
    expect(last[0]).toEqual({ kind: "text", text: "Do đó a = 1." });
  });

  it("render đúng đoạn Qwen hay sinh (2 khối align* + chữ dính sau \\end)", () => {
    const text = [
      "Chúng ta có thể viết $p(x)$ dưới dạng $ax^2 + bx + c$. Từ thông tin đã cho,",
      "\\begin{align*}",
      "4a - 2b + c &= 13, \\\\",
      "a + b + c &= -2, \\\\",
      "9a + 3b + c &= 8.",
      "\\end{align*}Lấy phương trình thứ nhất và thứ hai, chúng ta có",
      "\\begin{align*}",
      "-3a + 3b &= -15, \\\\",
      "8a + 2b &= 10.",
      "\\end{align*}Sau đó $-a + b = -5$ và $4a + b = 5$.",
    ].join("\n");

    expect(displayExpressions(text)).toHaveLength(2);
    const plain = textOnly(text);
    expect(plain).not.toContain("\\begin");
    expect(plain).not.toContain("&=");
    expect(plain).toContain("Lấy phương trình thứ nhất");
  });

  it("tự đóng align* bị cắt giữa chừng", () => {
    const displays = displayExpressions("\\begin{align*}a &= 1");
    expect(displays).toHaveLength(1);
    expect(displays[0].startsWith("\\begin{align*}")).toBe(true);
    expect(displays[0].endsWith("\\end{align*}")).toBe(true);
  });

  it("tự đóng $$ bị cắt giữa chừng", () => {
    const displays = displayExpressions("Kết quả $$x + 1");
    expect(displays).toHaveLength(1);
    expect(displays[0]).toBe("x + 1");
  });

  it("nhận diện \\frac, \\sqrt, x^{2} đứng lẻ ngoài $...$ thành inline math", () => {
    const lines = parseMathLines("Tính \\frac{1}{2} + \\sqrt{x+1} với x^{2} = 4");
    expect(lines).toHaveLength(1);
    expect(lines[0].filter((s) => s.kind === "inline").map((s) => (s as { kind: "inline"; expr: string }).expr)).toEqual([
      "\\frac{1}{2}",
      "\\sqrt{x+1}",
      "x^{2}",
    ]);
  });

  it("nhận diện \\boxed{...} đứng lẻ ngoài $...$ thành inline math", () => {
    const lines = parseMathLines(
      "Đáp án: \\boxed{\\frac{\\sqrt{5}}{2} + \\frac{7}{2}}"
    );
    expect(lines).toHaveLength(1);
    expect(
      lines[0]
        .filter((s) => s.kind === "inline")
        .map((s) => (s as { kind: "inline"; expr: string }).expr)
    ).toEqual(["\\boxed{\\frac{\\sqrt{5}}{2} + \\frac{7}{2}}"]);
  });

  it("render hệ phương trình \\begin{cases}...\\end{cases} thành khối display", () => {
    const text = "Giải hệ phương trình:\n\\begin{cases} 2x + y = 5 \\\\ 3x - 2y = 4 \\end{cases}";
    const displays = displayExpressions(text);
    expect(displays).toHaveLength(1);
    expect(displays[0]).toContain("2x + y = 5");
    expect(displays[0]).toContain("3x - 2y = 4");
  });

  it("không để sót dấu $ khi \\begin{cases}...\\end{cases} bị bọc trong $...$", () => {
    const text = "Giải hệ:\n$\\begin{cases} 2x + y = 5 \\\\ 3x - 2y = 4 \\end{cases}$";
    const displays = displayExpressions(text);
    expect(displays).toHaveLength(1);
    expect(displays[0].startsWith("\\begin{cases}")).toBe(true);
    expect(textOnly(text)).not.toContain("$");
  });
});

describe("splitPendingMath", () => {
  it("ẩn align* còn dở khi đang stream", () => {
    const { settled, pending } = splitPendingMath("Mở đầu\n\\begin{align*}\na &= 1");
    expect(settled).toBe("Mở đầu\n");
    expect(pending).toContain("\\begin{align*}");
  });

  it("ẩn $$ còn dở khi đang stream", () => {
    const { settled, pending } = splitPendingMath("Ta có $$x + 1");
    expect(settled).toBe("Ta có ");
    expect(pending).toBe("$$x + 1");
  });

  it("giữ nguyên khi công thức đã đóng", () => {
    const text = "Ta có $x = 1$ và \\begin{align*}a &= 2\\end{align*} xong.";
    expect(splitPendingMath(text).settled).toBe(text);
    expect(splitPendingMath(text).pending).toBe("");
  });
});

describe("stripDiagramCode", () => {
  it("bỏ khối [asy]...[/asy] và giữ nội dung toán", () => {
    const text = [
      "Ta có:",
      "[asy]",
      "unitsize(2 cm);",
      "pair A,B;",
      'label("$A$", A, A);',
      "draw(A--B);",
      "[/asy]",
      "Vậy $\\boxed{30^\\circ}$.",
    ].join("\n");
    const cleaned = stripDiagramCode(text);
    expect(cleaned).not.toContain("[asy]");
    expect(cleaned).not.toContain("label(");
    expect(cleaned).toContain("$\\boxed{30^\\circ}$");
  });

  it("bỏ khối chưa đóng do bị cắt token", () => {
    expect(stripDiagramCode("Mở bài\n[asy]\npair A;\ndraw(A--B);")).toBe("Mở bài");
    expect(stripDiagramCode("Mở bài\n\\begin{asy}\npair A;")).toBe("Mở bài");
  });

  it("parseMathLines lọc mã vẽ trước khi render", () => {
    const text = "Lời giải\n[asy]\npair A;\nlabel(\"$A$\", A);\n[/asy]\nKết quả 30°";
    expect(textOnly(text)).not.toContain("pair A");
    expect(textOnly(text)).not.toContain("label(");
    expect(textOnly(text)).toContain("Kết quả 30°");
  });
});

describe("stripDelimiters", () => {
  it("bỏ các loại delimiter", () => {
    expect(stripDelimiters("$$x$$")).toBe("x");
    expect(stripDelimiters("\\[x\\]")).toBe("x");
    expect(stripDelimiters("\\(x\\)")).toBe("x");
    expect(stripDelimiters("$x$")).toBe("x");
  });

  it("giữ nguyên khối \\begin...\\end", () => {
    const env = "\\begin{align*}a &= 1\\end{align*}";
    expect(stripDelimiters(env)).toBe(env);
  });
});
