import { describe, expect, it } from "vitest";
import { hasEmphasis, highlightLatex } from "./emphasis";

describe("highlightLatex", () => {
  it("bọc đoạn cần nhấn bằng textcolor", () => {
    const out = highlightLatex("\\Delta = (-5)^2 - 4\\cdot 2\\cdot 2", ["(-5)^2"]);
    expect(out).toContain("\\textcolor{#dc2626}{(-5)^2}");
  });

  it("không đổi gì khi không có emphasis", () => {
    const tex = "x = 1";
    expect(highlightLatex(tex, [])).toBe(tex);
    expect(highlightLatex(tex, undefined)).toBe(tex);
  });

  it("không bọc lặp nhiều lần", () => {
    const first = highlightLatex("(-5)^2", ["(-5)^2"]);
    const second = highlightLatex(first, ["(-5)^2"]);
    expect(first).toBe(second);
  });

  it("bỏ qua đoạn không xuất hiện trong công thức", () => {
    const tex = "x = 1";
    expect(highlightLatex(tex, ["(-5)^2"])).toBe(tex);
  });
});

describe("hasEmphasis", () => {
  it("phát hiện đúng đoạn có trong công thức", () => {
    expect(hasEmphasis("(-5)^2", ["(-5)^2"])).toBe(true);
    expect(hasEmphasis("(-5)^2", ["(3)^2"])).toBe(false);
  });
});
