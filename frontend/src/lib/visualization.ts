/**
 * Interactive Math Visualization — evaluator phía client (mathjs).
 *
 * Nguyên tắc: backend vẫn là nơi tính toán/kiểm chứng chính (SymPy). Hàm ở đây
 * phục vụ kéo thanh trượt tham số tức thời và fallback khi mất mạng; mọi kết
 * quả đều là ước lượng số học từ biểu thức, không lấy mẫu từ LLM.
 */

import {
  compileExpression,
  findExtrema,
  findIntersections,
  findRoots,
  makeFunction,
  safeEvaluate,
  type CompiledExpression,
} from "./graphing";
import type {
  VizExpression,
  VizMarker,
  VizSegments,
  VisualizationSpec,
} from "../types/visualization";
import { markerColorFor } from "../types/visualization";
import {
  activeMilestones,
  normalizeMathjsExpression,
  parameterScope,
  type ParameterValues,
} from "./visualizationCore";

export * from "./visualizationCore";

function makeNormalizedFunction(
  expression: string,
  scope: ParameterValues,
  variable: string
) {
  return makeFunction(normalizeMathjsExpression(expression), scope, variable);
}

function roundCoord(value: number, digits = 5): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

type NormalizedFunction = (value: number) => number | null;

function sampleExplicitLocal(
  expression: VizExpression,
  scope: ParameterValues,
  viewport: VisualizationSpec["viewport"],
  providedFn?: NormalizedFunction | null
): VizSegments {
  const fn = providedFn ?? makeNormalizedFunction(expression.expression, scope, "x");
  if (!fn) return [];
  let [xmin, xmax] = viewport.x;
  if (expression.domain) {
    xmin = Math.max(xmin, expression.domain[0]);
    xmax = Math.min(xmax, expression.domain[1]);
  }
  if (!(xmax > xmin)) return [];
  const yspan = viewport.y[1] - viewport.y[0];
  const maxJump = Math.max(40, yspan * 6);
  const segments: [number, number][][] = [];
  let current: [number, number][] = [];
  let previous: [number, number] | null = null;
  const count = 160;
  for (let index = 0; index <= count; index += 1) {
    const x = xmin + ((xmax - xmin) * index) / count;
    const y = fn(x);
    if (y === null || !Number.isFinite(y) || Math.abs(y) > 1e6) {
      if (current.length > 1) segments.push(current);
      current = [];
      previous = null;
      continue;
    }
    const point: [number, number] = [roundCoord(x), roundCoord(y)];
    if (
      previous &&
      Math.max(Math.abs(point[0] - previous[0]), Math.abs(point[1] - previous[1])) >
        maxJump
    ) {
      if (current.length > 1) segments.push(current);
      current = [];
    }
    current.push(point);
    previous = point;
  }
  if (current.length > 1) segments.push(current);
  return segments;
}

function sampleParametricLocal(
  fx: (t: number) => number | null,
  fy: (t: number) => number | null,
  tMin: number,
  tMax: number,
  viewport: VisualizationSpec["viewport"]
): VizSegments {
  if (!(tMax > tMin)) return [];
  const xspan = viewport.x[1] - viewport.x[0];
  const yspan = viewport.y[1] - viewport.y[0];
  const maxJump = Math.max(40, xspan * 4, yspan * 4);
  const segments: [number, number][][] = [];
  let current: [number, number][] = [];
  let previous: [number, number] | null = null;
  const count = 160;
  for (let index = 0; index <= count; index += 1) {
    const t = tMin + ((tMax - tMin) * index) / count;
    const x = fx(t);
    const y = fy(t);
    if (x === null || y === null || !Number.isFinite(x) || !Number.isFinite(y)) {
      if (current.length > 1) segments.push(current);
      current = [];
      previous = null;
      continue;
    }
    if (Math.abs(x) > 1e6 || Math.abs(y) > 1e6) {
      if (current.length > 1) segments.push(current);
      current = [];
      previous = null;
      continue;
    }
    const point: [number, number] = [roundCoord(x), roundCoord(y)];
    if (
      previous &&
      Math.max(Math.abs(point[0] - previous[0]), Math.abs(point[1] - previous[1])) >
        maxJump
    ) {
      if (current.length > 1) segments.push(current);
      current = [];
    }
    current.push(point);
    previous = point;
  }
  if (current.length > 1) segments.push(current);
  return segments;
}

function splitImplicitExpression(raw: string): string | null {
  const text = (raw || "").trim();
  if (!text) return null;
  if (text.includes("=")) {
    const parts = text.split("=");
    if (parts.length !== 2) return null;
    return `(${parts[0]}) - (${parts[1]})`;
  }
  return text;
}

function implicitSegmentsLocal(
  expression: VizExpression,
  scope: ParameterValues,
  viewport: VisualizationSpec["viewport"]
): VizSegments {
  const source = splitImplicitExpression(expression.expression);
  if (!source) return [];
  let compiled: CompiledExpression;
  try {
    compiled = compileExpression(normalizeMathjsExpression(source));
  } catch {
    return [];
  }
  const grid = 56;
  const [x0, x1] = viewport.x;
  const [y0, y1] = viewport.y;
  if (!(x1 > x0) || !(y1 > y0)) return [];
  const nx = grid;
  const ny = grid;
  const xs: number[] = [];
  const ys: number[] = [];
  for (let i = 0; i <= nx; i += 1) xs.push(x0 + ((x1 - x0) * i) / nx);
  for (let j = 0; j <= ny; j += 1) ys.push(y0 + ((y1 - y0) * j) / ny);

  const values: (number | null)[][] = [];
  for (let j = 0; j <= ny; j += 1) {
    const row: (number | null)[] = [];
    for (let i = 0; i <= nx; i += 1) {
      const value = safeEvaluate(compiled, { ...scope, x: xs[i], y: ys[j] });
      row.push(value !== null && Math.abs(value) <= 1e12 ? value : null);
    }
    values.push(row);
  }

  const segments: [number, number][][] = [];
  let count = 0;
  const maxSegments = 520;

  const edge = (
    xa: number,
    ya: number,
    va: number | null,
    xb: number,
    yb: number,
    vb: number | null
  ): [number, number] | null => {
    if (va === null || vb === null) return null;
    if (Math.abs(vb - va) < 1e-15) return [(xa + xb) / 2, (ya + yb) / 2];
    const t = Math.max(0, Math.min(1, -va / (vb - va)));
    return [xa + t * (xb - xa), ya + t * (yb - ya)];
  };
  const add = (a: [number, number] | null, b: [number, number] | null) => {
    if (!a || !b || count >= maxSegments) return;
    if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9) return;
    segments.push([
      [roundCoord(a[0]), roundCoord(a[1])],
      [roundCoord(b[0]), roundCoord(b[1])],
    ]);
    count += 1;
  };

  for (let j = 0; j < ny; j += 1) {
    for (let i = 0; i < nx; i += 1) {
      const v0 = values[j][i];
      const v1 = values[j][i + 1];
      const v2 = values[j + 1][i + 1];
      const v3 = values[j + 1][i];
      if (v0 === null || v1 === null || v2 === null || v3 === null) continue;
      const xa = xs[i];
      const xb = xs[i + 1];
      const ya = ys[j];
      const yb = ys[j + 1];
      const crossings: [number, number][] = [];
      if (v0 < 0 !== v1 < 0) {
        const p = edge(xa, ya, v0, xb, ya, v1);
        if (p) crossings.push(p);
      }
      if (v1 < 0 !== v2 < 0) {
        const p = edge(xb, ya, v1, xb, yb, v2);
        if (p) crossings.push(p);
      }
      if (v2 < 0 !== v3 < 0) {
        const p = edge(xb, yb, v2, xa, yb, v3);
        if (p) crossings.push(p);
      }
      if (v3 < 0 !== v0 < 0) {
        const p = edge(xa, yb, v3, xa, ya, v0);
        if (p) crossings.push(p);
      }
      if (crossings.length === 2) {
        add(crossings[0], crossings[1]);
      } else if (crossings.length === 4) {
        add(crossings[0], crossings[1]);
        add(crossings[2], crossings[3]);
      }
    }
  }
  return segments;
}

export function sampleExpressionLocal(
  expression: VizExpression,
  scope: ParameterValues,
  viewport: VisualizationSpec["viewport"],
  providedFn?: NormalizedFunction | null
): VizSegments {
  if (!expression.visible) return [];
  try {
    switch (expression.kind) {
      case "explicit":
      case "inequality":
        return sampleExplicitLocal(expression, scope, viewport, providedFn);
      case "parametric": {
        const fx = makeNormalizedFunction(expression.x_expression || expression.expression, scope, "t");
        const fy = makeNormalizedFunction(expression.y_expression, scope, "t");
        if (!fx || !fy) return [];
        const [tMin, tMax] = expression.t_range ?? [0, Math.PI * 2];
        return sampleParametricLocal(fx, fy, tMin, tMax, viewport);
      }
      case "polar": {
        const fr = makeNormalizedFunction(expression.expression, scope, "theta");
        if (!fr) return [];
        const [thetaMin, thetaMax] = expression.theta_range ?? [0, Math.PI * 2];
        return sampleParametricLocal(
          (theta) => {
            const r = fr(theta);
            return r === null ? null : r * Math.cos(theta);
          },
          (theta) => {
            const r = fr(theta);
            return r === null ? null : r * Math.sin(theta);
          },
          thetaMin,
          thetaMax,
          viewport
        );
      }
      case "implicit":
        return implicitSegmentsLocal(expression, scope, viewport);
      default:
        return [];
    }
  } catch {
    return [];
  }
}

function isQuadraticLike(expression: string): boolean {
  return /x\s*(?:\^\s*2|\*\s*x)/i.test(expression);
}

/** Phân tích số học phía client để marker cập nhật tức thời khi kéo tham số. */
export function analyzeExplicitLocal(
  expression: VizExpression,
  scope: ParameterValues,
  viewport: VisualizationSpec["viewport"],
  providedFn?: NormalizedFunction | null
): VizMarker[] {
  const fn = providedFn ?? makeNormalizedFunction(expression.expression, scope, "x");
  if (!fn) return [];
  const [xmin, xmax] = viewport.x;
  const markers: VizMarker[] = [];

  for (const root of findRoots(fn, xmin, xmax, 160)) {
    const x = roundCoord(root);
    markers.push({
      x,
      y: 0,
      label: "Nghiệm",
      kind: "root",
      color: markerColorFor("root"),
    });
  }

  const extrema = findExtrema(fn, xmin, xmax, 100);
  const quadratic = isQuadraticLike(expression.expression);
  const seenExtrema: number[] = [];
  for (const item of extrema) {
    const x = roundCoord(item.x);
    if (seenExtrema.some((existing) => Math.abs(existing - x) < 1e-3)) continue;
    seenExtrema.push(x);
    markers.push({
      x,
      y: roundCoord(item.y),
      label: quadratic ? "Đỉnh" : item.type === "max" ? "Cực đại" : "Cực tiểu",
      kind: quadratic ? "vertex" : item.type,
      color: quadratic ? markerColorFor("vertex") : markerColorFor(item.type),
    });
  }

  if (xmin <= 0 && xmax >= 0) {
    const zero = fn(0);
    if (zero !== null && Number.isFinite(zero)) {
      markers.push({
        x: 0,
        y: roundCoord(zero),
        label: "Giao Oy",
        kind: "intercept",
        color: markerColorFor("intercept"),
      });
    }
  }
  return markers;
}

function dedupeMarkers(markers: VizMarker[]): VizMarker[] {
  const out: VizMarker[] = [];
  const seen = new Set<string>();
  for (const marker of markers) {
    if (!Number.isFinite(marker.x) || !Number.isFinite(marker.y)) continue;
    const key = `${marker.kind}|${marker.x.toFixed(3)}|${marker.y.toFixed(3)}|${marker.label}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(marker);
  }
  return out.slice(0, 48);
}

export interface LocalEvaluationResult {
  samples: Record<string, VizSegments>;
  markers: VizMarker[];
}

/**
 * Tính mẫu + marker từ spec với tham số hiện tại (thay backend tức thời).
 * Marker gắn `step_id` hoặc loại đặc biệt trong spec được giữ lại.
 */
export function evaluateVisualizationLocally(
  spec: VisualizationSpec,
  overrides: ParameterValues = {},
  options: { includeSamples?: boolean } = {}
): LocalEvaluationResult {
  const includeSamples = options.includeSamples ?? true;
  if (spec.kind !== "graph2d") {
    return { samples: {}, markers: spec.markers ?? [] };
  }
  const scope = parameterScope(spec, overrides);
  const samples: Record<string, VizSegments> = {};
  const expressions = (spec.expressions ?? []).filter((expr) => expr.visible);
  // Biên dịch mỗi biểu thức explicit đúng một lần cho cả vẽ mẫu, marker và giao điểm.
  const compiledExplicit = new Map<string, NormalizedFunction | null>();
  for (const expression of expressions) {
    if (expression.kind === "explicit" || expression.kind === "inequality") {
      compiledExplicit.set(
        expression.id,
        makeNormalizedFunction(expression.expression, scope, "x")
      );
    }
  }
  if (includeSamples) {
    for (const expression of expressions) {
      samples[expression.id] = sampleExpressionLocal(
        expression,
        scope,
        spec.viewport,
        compiledExplicit.get(expression.id)
      );
    }
  }

  const computed: VizMarker[] = [];
  const explicitVisible = expressions.filter(
    (expr) => expr.kind === "explicit" || expr.kind === "inequality"
  );
  if (explicitVisible.length > 0) {
    computed.push(
      ...analyzeExplicitLocal(
        explicitVisible[0],
        scope,
        spec.viewport,
        compiledExplicit.get(explicitVisible[0].id)
      )
    );
  }
  // Giao điểm giữa hàm explicit đầu tiên và các hàm explicit còn lại.
  if (explicitVisible.length > 1) {
    const first =
      compiledExplicit.get(explicitVisible[0].id) ??
      makeNormalizedFunction(explicitVisible[0].expression, scope, "x");
    if (first) {
      for (const other of explicitVisible.slice(1)) {
        const second =
          compiledExplicit.get(other.id) ??
          makeNormalizedFunction(other.expression, scope, "x");
        if (!second) continue;
        const roots = findIntersections(
          first,
          second,
          spec.viewport.x[0],
          spec.viewport.x[1],
          160
        );
        for (const root of roots) {
          const y = first(root);
          const y2 = second(root);
          if (y === null || y2 === null || Math.abs(y - y2) > 1e-3) continue;
          computed.push({
            x: roundCoord(root),
            y: roundCoord((y + y2) / 2),
            label: "Giao điểm",
            kind: "intersection",
            color: markerColorFor("intersection"),
          });
        }
      }
    }
  }
  // Marker phát sáng của mốc tham số đang hoạt động (Δ = 0, tiếp xúc...).
  const milestoneMarkers: VizMarker[] = [];
  for (const milestone of activeMilestones(spec, scope)) {
    if (
      typeof milestone.x !== "number" ||
      typeof milestone.y !== "number" ||
      !Number.isFinite(milestone.x) ||
      !Number.isFinite(milestone.y)
    ) {
      continue;
    }
    milestoneMarkers.push({
      x: milestone.x,
      y: milestone.y,
      label: milestone.label || `${milestone.name} = ${milestone.value}`,
      kind: "milestone",
      color: milestone.color || "#f59e0b",
      step_id: "param-milestone",
      highlight: true,
      note: milestone.note,
    });
  }
  // Giữ marker tùy chỉnh từ spec (ví dụ marker đã gắn step_id).
  const keepFromSpec = (spec.markers ?? []).filter(
    (marker) =>
      marker.step_id ||
      marker.highlight ||
      marker.kind === "milestone" ||
      (!["root", "vertex", "intercept", "intersection", "max", "min"].includes(marker.kind))
  );
  return {
    samples,
    markers: dedupeMarkers([...computed, ...milestoneMarkers, ...keepFromSpec]),
  };
}

