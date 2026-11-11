import { describe, expect, it } from "vitest";
import {
  collectParameters,
  findExtrema,
  findIntersections,
  findRoots,
  integrate,
  numericalDerivative,
  sampleCurve,
  sampleParametric,
} from "./graphing";

describe("graphing math", () => {
  it("tìm nghiệm của đa thức", () => {
    const roots = findRoots((x) => x * x - 4, -10, 10);
    expect(roots).toHaveLength(2);
    expect(roots[0]).toBeCloseTo(-2, 6);
    expect(roots[1]).toBeCloseTo(2, 6);
  });

  it("tìm giao điểm của hai hàm", () => {
    const roots = findIntersections(
      (x) => x * x,
      (x) => x + 2,
      -10,
      10
    );
    expect(roots).toHaveLength(2);
    expect(roots[0]).toBeCloseTo(-1, 6);
    expect(roots[1]).toBeCloseTo(2, 6);
  });

  it("tính đạo hàm số", () => {
    const derivative = numericalDerivative((x) => x * x, 2);
    expect(derivative).not.toBeNull();
    expect(derivative!).toBeCloseTo(4, 4);
  });

  it("tìm cực trị của parabol", () => {
    const extrema = findExtrema((x) => x * x - 2 * x, -5, 5);
    expect(extrema.length).toBeGreaterThanOrEqual(1);
    expect(extrema[0].x).toBeCloseTo(1, 1);
    expect(extrema[0].type).toBe("min");
  });

  it("tính tích phân Simpson", () => {
    const value = integrate((x) => x * x, 0, 1);
    expect(value).not.toBeNull();
    expect(value!).toBeCloseTo(1 / 3, 4);
  });

  it("ngắt đoạn đồ thị tại tiệm cận", () => {
    const segments = sampleCurve((x) => 1 / x, -1, 1, 200, 100);
    expect(segments.length).toBeGreaterThanOrEqual(2);
  });

  it("lấy mẫu đường tham số", () => {
    const segments = sampleParametric(
      (t) => Math.cos(t),
      (t) => Math.sin(t),
      0,
      Math.PI * 2,
      120
    );
    expect(segments).toHaveLength(1);
    expect(segments[0].length).toBeGreaterThan(100);
  });

  it("gom tham số tự do, loại biến đặc biệt", () => {
    const params = collectParameters(["a*x^2 + b*sin(x)", "a*t + cos(theta)"]);
    expect(params).toEqual(["a", "b"]);
  });
});
