import { compile, parse, type EvalFunction } from "mathjs";
import * as mathjs from "mathjs";

export interface CurvePoint {
  x: number;
  y: number;
}

const RESERVED_SYMBOLS = new Set([
  "x",
  "y",
  "t",
  "theta",
  "r",
  "e",
  "pi",
  "i",
  "Infinity",
  "NaN",
  "true",
  "false",
]);

/** Toàn bộ hàm/hằng số mathjs export sẵn — không coi là tham số. */
const MATHJS_KEYS = new Set(Object.keys(mathjs));

export function evaluateNumber(value: unknown): number | null {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }
  if (typeof value === "object" && value !== null && "re" in value) {
    const re = (value as { re?: unknown }).re;
    const im = (value as { im?: unknown }).im ?? 0;
    if (typeof re === "number" && im === 0) {
      return Number.isFinite(re) ? re : null;
    }
    return null;
  }
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

type Scope = Record<string, number>;

export type CompiledExpression = EvalFunction;

/** Compile biểu thức mathjs; ném lỗi nếu cú pháp sai. */
export function compileExpression(expression: string): CompiledExpression {
  return compile(expression);
}

/** Compile + đánh giá; trả về null thay vì ném lỗi khi chạy. */
export function safeEvaluate(
  compiled: CompiledExpression | null,
  scope: Scope
): number | null {
  if (!compiled) return null;
  try {
    return evaluateNumber(compiled.evaluate(scope));
  } catch {
    return null;
  }
}

export function makeFunction(
  expression: string,
  parameters: Scope,
  variable: string
): ((value: number) => number | null) | null {
  let compiled: CompiledExpression;
  try {
    compiled = compile(expression);
  } catch {
    return null;
  }
  return (value: number) => safeEvaluate(compiled, { ...parameters, [variable]: value });
}

/** Quét tìm các ký hiệu tự do (tham số) trong biểu thức. */
export function collectParameters(expressions: string[]): string[] {
  const found = new Set<string>();
  for (const source of expressions) {
    if (!source.trim()) continue;
    let node;
    try {
      node = parse(source);
    } catch {
      continue;
    }
    node.traverse((child) => {
      const candidate = child as { isSymbolNode?: boolean; name?: string };
      if (candidate.isSymbolNode && candidate.name) {
        const name = candidate.name;
        if (
          !RESERVED_SYMBOLS.has(name) &&
          !MATHJS_KEYS.has(name) &&
          /^[a-zA-Z_][a-zA-Z0-9_]*$/.test(name)
        ) {
          found.add(name);
        }
      }
    });
  }
  return [...found].sort();
}

/**
 * Lấy mẫu y = f(x) theo từng đoạn liên tục.
 * Ngắt đoạn khi giá trị không xác định hoặc bước nhảy quá lớn (tiệm cận).
 */
export function sampleCurve(
  fn: (x: number) => number | null,
  xMin: number,
  xMax: number,
  count = 400,
  maxJump = Number.POSITIVE_INFINITY
): CurvePoint[][] {
  const segments: CurvePoint[][] = [];
  let current: CurvePoint[] = [];
  let previous: CurvePoint | null = null;

  for (let i = 0; i <= count; i += 1) {
    const x = xMin + ((xMax - xMin) * i) / count;
    const y = fn(x);
    if (y === null || !Number.isFinite(y)) {
      if (current.length > 1) segments.push(current);
      current = [];
      previous = null;
      continue;
    }
    if (previous && Math.abs(y - previous.y) > maxJump) {
      if (current.length > 1) segments.push(current);
      current = [];
    }
    current.push({ x, y });
    previous = { x, y };
  }
  if (current.length > 1) segments.push(current);
  return segments;
}

/** Lấy mẫu đường tham số; ngắt đoạn tại điểm không xác định. */
export function sampleParametric(
  fx: (t: number) => number | null,
  fy: (t: number) => number | null,
  tMin: number,
  tMax: number,
  count = 600
): CurvePoint[][] {
  const segments: CurvePoint[][] = [];
  let current: CurvePoint[] = [];

  for (let i = 0; i <= count; i += 1) {
    const t = tMin + ((tMax - tMin) * i) / count;
    const x = fx(t);
    const y = fy(t);
    if (x === null || y === null || !Number.isFinite(x) || !Number.isFinite(y)) {
      if (current.length > 1) segments.push(current);
      current = [];
      continue;
    }
    current.push({ x, y });
  }
  if (current.length > 1) segments.push(current);
  return segments;
}

function bisect(
  fn: (x: number) => number | null,
  a: number,
  b: number,
  fa: number,
  iterations = 48
): number | null {
  let lo = a;
  let hi = b;
  let flo = fa;
  for (let i = 0; i < iterations; i += 1) {
    const mid = (lo + hi) / 2;
    const fmid = fn(mid);
    if (fmid === null) return null;
    if (Math.abs(fmid) < 1e-12) return mid;
    if (flo * fmid < 0) {
      hi = mid;
    } else {
      lo = mid;
      flo = fmid;
    }
  }
  return (lo + hi) / 2;
}

function dedupeRoots(roots: number[], tolerance = 1e-6): number[] {
  const sorted = [...roots].sort((a, b) => a - b);
  const out: number[] = [];
  for (const root of sorted) {
    if (out.every((existing) => Math.abs(existing - root) > tolerance)) {
      out.push(root);
    }
  }
  return out;
}

/** Tìm nghiệm trong [min, max] bằng quét dấu + chia đôi. */
export function findRoots(
  fn: (x: number) => number | null,
  min: number,
  max: number,
  samples = 800
): number[] {
  if (!(max > min)) return [];
  const roots: number[] = [];
  let prevX = min;
  let prevY = fn(min);

  if (prevY !== null && Math.abs(prevY) < 1e-10) roots.push(min);

  for (let i = 1; i <= samples; i += 1) {
    const x = min + ((max - min) * i) / samples;
    const y = fn(x);
    if (y === null) {
      prevX = x;
      prevY = null;
      continue;
    }
    if (Math.abs(y) < 1e-10) {
      roots.push(x);
    } else if (prevY !== null && prevY * y < 0) {
      const root = bisect(fn, prevX, x, prevY);
      if (root !== null && Number.isFinite(root)) roots.push(root);
    }
    prevX = x;
    prevY = y;
  }

  // Kiểm tra lại các nghiệm ngoài biên.
  if (prevY !== null && Math.abs(prevY) < 1e-10) roots.push(max);
  return dedupeRoots(roots);
}

/** Giao điểm của hai hàm trong [min, max]. */
export function findIntersections(
  f: (x: number) => number | null,
  g: (x: number) => number | null,
  min: number,
  max: number,
  samples = 800
): number[] {
  return findRoots((x) => {
    const fv = f(x);
    const gv = g(x);
    if (fv === null || gv === null) return null;
    return fv - gv;
  }, min, max, samples);
}

/** Đạo hàm số trung tâm (dự phòng khi không biểu diễn ký hiệu được). */
export function numericalDerivative(
  fn: (x: number) => number | null,
  x: number,
  h = 1e-5
): number | null {
  const forward = fn(x + h);
  const backward = fn(x - h);
  if (forward !== null && backward !== null) {
    return (forward - backward) / (2 * h);
  }
  const center = fn(x);
  if (forward !== null && center !== null) return (forward - center) / h;
  if (backward !== null && center !== null) return (center - backward) / h;
  return null;
}

export interface Extremum {
  x: number;
  y: number;
  type: "max" | "min";
}

/** Tìm cực trị bằng cách quét dấu đạo hàm. */
export function findExtrema(
  fn: (x: number) => number | null,
  min: number,
  max: number,
  samples = 600
): Extremum[] {
  if (!(max > min)) return [];
  const extrema: Extremum[] = [];
  const step = (max - min) / samples;
  let prevDerivative = numericalDerivative(fn, min);

  for (let i = 1; i <= samples; i += 1) {
    const x = min + i * step;
    const derivative = numericalDerivative(fn, x);
    if (derivative !== null && prevDerivative !== null) {
      if (prevDerivative < 0 && derivative >= 0) {
        const y = fn(x);
        if (y !== null) extrema.push({ x, y, type: "min" });
      } else if (prevDerivative > 0 && derivative <= 0) {
        const y = fn(x);
        if (y !== null) extrema.push({ x, y, type: "max" });
      }
    }
    if (derivative !== null) prevDerivative = derivative;
  }
  return extrema;
}

/** Tích phân Simpson (lặp 2 lần); null nếu hàm không xác định tại nhiều điểm. */
export function integrate(
  fn: (x: number) => number | null,
  a: number,
  b: number,
  samples = 400
): number | null {
  if (!(b > a)) return 0;
  const n = samples % 2 === 0 ? samples : samples + 1;
  const h = (b - a) / n;
  const values: number[] = [];

  for (let i = 0; i <= n; i += 1) {
    const x = a + i * h;
    const y = fn(x);
    if (y === null) return null;
    values.push(y);
  }

  let odd = 0;
  let even = 0;
  for (let i = 1; i < n; i += 1) {
    if (i % 2 === 0) even += values[i];
    else odd += values[i];
  }
  return ((values[0] + values[n] + 4 * odd + 2 * even) * h) / 3;
}

export function formatNumber(value: number, digits = 4): string {
  if (!Number.isFinite(value)) return "—";
  const abs = Math.abs(value);
  if (abs !== 0 && (abs >= 1e9 || abs < 1e-6)) {
    return value.toExponential(2);
  }
  const rounded = Number(value.toFixed(digits));
  return String(rounded);
}
