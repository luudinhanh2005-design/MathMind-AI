/**
 * Hàm thuần (không phụ thuộc mathjs/mafs) cho Interactive Math Visualization.
 *
 * Nằm tách khỏi `lib/visualization.ts` để `VisualizationCard` không kéo mathjs
 * vào bundle chính; phần tính mẫu cục bộ được lazy-load.
 */

import type {
  VisualizationSpec,
  VizMarker,
  VizParameter,
  VizParameterMilestone,
} from "../types/visualization";

export type ParameterValues = Record<string, number>;

export function parameterScope(
  spec: Pick<VisualizationSpec, "parameters">,
  overrides: ParameterValues = {}
): ParameterValues {
  const scope: ParameterValues = {};
  for (const parameter of spec.parameters ?? []) {
    if (Number.isFinite(parameter.value)) scope[parameter.name] = parameter.value;
  }
  for (const [name, value] of Object.entries(overrides)) {
    if (Number.isFinite(value)) scope[name] = value;
  }
  return scope;
}

export function defaultParameterValues(spec: VisualizationSpec): ParameterValues {
  return parameterScope(spec);
}

/** Chuẩn hoá cú pháp backend chấp nhận nhưng mathjs không hiểu (`**`, `ln`, `Abs`, `E`). */
export function normalizeMathjsExpression(source: string): string {
  return String(source ?? "")
    .replace(/[−–]/g, "-")
    .replace(/[×·]/g, "*")
    .replace(/÷/g, "/")
    .replace(/π/g, "pi")
    .replace(/θ/g, "theta")
    .replace(/[{}]/g, (brace) => (brace === "{" ? "(" : ")"))
    .replace(/\*\*/g, "^")
    .replace(/\bln\s*\(/gi, "log(")
    .replace(/\bAbs\s*\(/g, "abs(")
    .replace(/\bE\b/g, "e");
}

/** Nhận biết đồ thị parabol (có x²) để tự mở đồ thị sau khi giải. */
export function isQuadraticSpecs(specs: Pick<VisualizationSpec, "expressions">[]): boolean {
  return specs.some((spec) =>
    (spec.expressions ?? []).some(
      (expression) =>
        /x\s*\^\s*2|x\s*\*\*\s*2/.test(expression.expression || "") ||
        /x\s*\^\s*2|x\s*\*\*\s*2/.test(expression.x_expression || "")
    )
  );
}

/** Gợi ý loại marker nên nhấn mạnh theo nội dung bước giải đang chọn. */
export function highlightKindsForStep(text: string): Set<string> | null {
  const lowered = (text || "").toLowerCase();
  if (!lowered.trim()) return null;
  const kinds = new Set<string>();
  if (/nghiệm|nghiệm kép|giải phương trình|x\s*=|nghiệm thực/.test(lowered)) {
    kinds.add("root");
  }
  if (/đỉnh|parabol|bề lõm|cực trị|cực đại|cực tiểu|tọa độ đỉnh/.test(lowered)) {
    kinds.add("vertex");
    kinds.add("max");
    kinds.add("min");
  }
  if (/giao điểm|giao nhau|cắt nhau|tương giao/.test(lowered)) {
    kinds.add("intersection");
  }
  if (/trục tung|giao oy|y-intercept|tung độ gốc/.test(lowered)) {
    kinds.add("intercept");
  }
  if (/tổng quát|hình dạng|đồ thị hàm|vẽ đồ thị|parabol/.test(lowered)) {
    kinds.add("vertex");
    kinds.add("max");
    kinds.add("min");
  }
  return kinds.size > 0 ? kinds : null;
}

export function parameterPatch(
  spec: VisualizationSpec,
  values: ParameterValues
): VizParameter[] {
  return (spec.parameters ?? []).map((parameter) =>
    parameter.name in values
      ? { ...parameter, value: values[parameter.name] }
      : parameter
  );
}

export function clampParameter(
  parameter: VizParameter,
  value: number,
  snapValues: number[] = []
): number {
  if (!Number.isFinite(value)) return parameter.value;
  const clamped = Math.max(parameter.min, Math.min(parameter.max, value));
  const step = parameter.step > 0 ? parameter.step : 0.1;
  const stepText = String(step);
  const exponent = stepText.includes("e-")
    ? Number(stepText.split("e-")[1])
    : 0;
  const decimals = Math.max(
    exponent,
    Math.min(6, (stepText.split(".")[1] || "").length)
  );
  let nearest: number | null = null;
  let nearestDistance = Infinity;
  for (const snap of snapValues) {
    if (!Number.isFinite(snap)) continue;
    if (snap < parameter.min - 1e-9 || snap > parameter.max + 1e-9) continue;
    const distance = Math.abs(clamped - snap);
    if (distance < nearestDistance) {
      nearestDistance = distance;
      nearest = snap;
    }
  }
  if (nearest !== null && nearestDistance <= Math.max(step * 0.35, 1e-9)) {
    return Number(nearest.toFixed(6));
  }
  return Number((Math.round(clamped / step) * step).toFixed(decimals));
}

/** Spec có mốc tham số (ví dụ nơi Δ = 0) — dùng để tự mở đồ thị. */
export function hasParameterMilestones(
  specs: Pick<VisualizationSpec, "parameter_milestones">[]
): boolean {
  return (specs ?? []).some(
    (spec) => (spec.parameter_milestones?.length ?? 0) > 0
  );
}

/** Các mốc đang trùng đúng giá trị tham số hiện tại (sai số 1e-6). */
export function activeMilestones(
  spec: Pick<VisualizationSpec, "parameters" | "parameter_milestones">,
  overrides: ParameterValues = {}
): VizParameterMilestone[] {
  const scope = parameterScope(spec, overrides);
  return (spec.parameter_milestones ?? []).filter((milestone) => {
    const current = scope[milestone.name];
    return (
      typeof current === "number" &&
      Number.isFinite(current) &&
      Math.abs(current - milestone.value) <= 1e-6
    );
  });
}

/** Mô tả ngắn gọn cho từng marker (hiển thị dưới dạng chip). */
export function markerSummary(marker: VizMarker): string {
  const format = (value: number) => {
    const rounded = Number(value.toFixed(3));
    return String(rounded);
  };
  if (typeof marker.z === "number" && Number.isFinite(marker.z)) {
    return `${marker.label || "Điểm"} (${format(marker.x)}; ${format(marker.y)}; ${format(marker.z)})`;
  }
  if (marker.label === "Nghiệm") return `Nghiệm x = ${format(marker.x)}`;
  if (marker.label === "Đỉnh") {
    return `Đỉnh (${format(marker.x)}; ${format(marker.y)})`;
  }
  if (marker.label === "Giao Oy") return `Giao Oy (0; ${format(marker.y)})`;
  if (marker.label === "Giao điểm") {
    return `Giao điểm (${format(marker.x)}; ${format(marker.y)})`;
  }
  return `${marker.label} (${format(marker.x)}; ${format(marker.y)})`;
}

/** Chuyển marker sang toạ độ an toàn cho SVG/Mafs. */
export function visibleMarkers(
  markers: VizMarker[],
  viewport: VisualizationSpec["viewport"],
  margin = 0.15
): VizMarker[] {
  const xspan = viewport.x[1] - viewport.x[0];
  const yspan = viewport.y[1] - viewport.y[0];
  return markers.filter(
    (marker) =>
      Number.isFinite(marker.x) &&
      Number.isFinite(marker.y) &&
      marker.x >= viewport.x[0] - xspan * margin &&
      marker.x <= viewport.x[1] + xspan * margin &&
      marker.y >= viewport.y[0] - yspan * margin &&
      marker.y <= viewport.y[1] + yspan * margin
  );
}
