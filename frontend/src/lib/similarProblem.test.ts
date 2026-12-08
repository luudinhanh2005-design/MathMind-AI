import { describe, expect, it } from "vitest";
import { buildSimilarQuadratic } from "./similarProblem";

function coefficients(equation: string): { a: number; b: number; c: number } {
  const [left] = equation.split("=");
  const aMatch = left.match(/([+-]?\d*)x²/);
  const a = aMatch && aMatch[1] ? Number(aMatch[1]) : 1;
  const bMatch = left.match(/([+-]\s*\d*)x(?!²)/);
  const rawB = bMatch?.[1]?.replace(/\s+/g, "") || "";
  const b =
    rawB === "+" ? 1 : rawB === "-" ? -1 : rawB ? Number(rawB) : 0;
  const rest = left
    .replace(/([+-]?\d*)x²/, "")
    .replace(/([+-]\s*\d*)x(?!²)/, "");
  const cMatch = rest.match(/([+-]\s*\d+)/);
  const c = cMatch ? Number(cMatch[1].replace(/\s+/g, "")) : 0;
  return { a, b, c };
}

describe("buildSimilarQuadratic", () => {
  it("sinh phương trình có hai nghiệm nguyên", () => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      const equation = buildSimilarQuadratic("có hai nghiệm nguyên");
      expect(equation).toBeTruthy();
      const { a, b, c } = coefficients(equation as string);
      const delta = b * b - 4 * a * c;
      expect(delta).toBeGreaterThan(0);
      expect(Number.isInteger(Math.sqrt(delta))).toBe(true);
    }
  });

  it("tôn trọng yêu cầu hệ số a = 1", () => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      const equation = buildSimilarQuadratic("có hai nghiệm nguyên và a = 1");
      expect(equation).toBeTruthy();
      expect(equation?.startsWith("x²")).toBe(true);
    }
  });

  it("sinh phương trình có nghiệm kép", () => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      const equation = buildSimilarQuadratic("có nghiệm kép");
      const { a, b, c } = coefficients(equation as string);
      expect(b * b - 4 * a * c).toBe(0);
    }
  });

  it("sinh phương trình vô nghiệm thực", () => {
    const equation = buildSimilarQuadratic("phương trình vô nghiệm");
    const { a, b, c } = coefficients(equation as string);
    expect(b * b - 4 * a * c).toBeLessThan(0);
  });

  it("sinh phương trình có hai nghiệm trái dấu", () => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      const equation = buildSimilarQuadratic("có hai nghiệm trái dấu");
      const { a, c } = coefficients(equation as string);
      expect(c / a).toBeLessThan(0);
    }
  });

  it("sinh phương trình có nghiệm phân số", () => {
    for (let attempt = 0; attempt < 5; attempt += 1) {
      const equation = buildSimilarQuadratic("nghiệm là phân số");
      const { a, b, c } = coefficients(equation as string);
      expect(b * b - 4 * a * c).toBeGreaterThan(0);
    }
  });

  it("trả null khi mô tả không đủ rõ", () => {
    expect(buildSimilarQuadratic("")).toBeNull();
  });

  it("không lặp lại đúng đề đang giải", () => {
    const equation = buildSimilarQuadratic("có hai nghiệm nguyên") as string;
    const next = buildSimilarQuadratic(
      "có hai nghiệm nguyên",
      equation
    ) as string;
    expect(next).toBeTruthy();
    expect(next).not.toBe(equation);
  });
});
