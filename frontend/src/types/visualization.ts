/** Interactive Math Visualization — spec v1 (khớp backend app/schemas/visualization.py). */

import type { SolutionGraph } from "./solution";

export type VizExpressionKind =
  | "explicit"
  | "parametric"
  | "polar"
  | "inequality"
  | "implicit"
  | "parametric_surface";

export type VizInequality = ">" | ">=" | "<" | "<=";
export type VizVisibility = "private" | "unlisted" | "public";
export type VizKind =
  | "graph2d"
  | "graph3d"
  | "geometry2d"
  | "geometry3d"
  | "numberline";

export interface VizViewport {
  x: [number, number];
  y: [number, number];
}

export interface VizExpression {
  id: string;
  kind: VizExpressionKind;
  expression: string;
  x_expression: string;
  y_expression: string;
  z_expression?: string;
  domain?: [number, number] | null;
  t_range?: [number, number] | null;
  theta_range?: [number, number] | null;
  u_range?: [number, number] | null;
  v_range?: [number, number] | null;
  inequality: VizInequality;
  color: string;
  visible: boolean;
  weight: number;
  label: string;
}

export interface VizParameter {
  name: string;
  value: number;
  min: number;
  max: number;
  step: number;
  label?: string;
}

export interface VizMarker {
  x: number;
  y: number;
  z?: number | null;
  label: string;
  kind: string;
  color: string;
  step_id?: string | null;
  highlight?: boolean;
  note?: string;
}

export interface VizParameterMilestone {
  name: string;
  value: number;
  label: string;
  note: string;
  kind: string;
  x?: number | null;
  y?: number | null;
  color?: string;
}

export interface VizAnalysis {
  variable?: string;
  expression?: string;
  derivative?: string;
  roots?: { x: number; y: number }[];
  vertex?: { x: number; y: number } | null;
  y_intercept?: { x: number; y: number } | null;
  extrema?: { x: number; y: number; type: string }[];
  intersections?: { x: number; y: number }[];
  verified_by?: string;
  is_surface?: boolean;
  z_min?: number | null;
  z_max?: number | null;
  is_polynomial?: boolean;
  [key: string]: unknown;
}

export interface VisualizationSpec {
  version: "1.0";
  template?: string;
  title: string;
  kind: VizKind;
  expressions: VizExpression[];
  parameters: VizParameter[];
  viewport: VizViewport;
  markers: VizMarker[];
  parameter_milestones?: VizParameterMilestone[];
  analysis: VizAnalysis;
  geometry: Record<string, unknown>;
  step_ids: string[];
  caption: string;
  source: string;
}

export type VizPoint = [number, number] | [number, number, number];
export type VizSegments = VizPoint[][];

export interface VisualizationRenderResult {
  spec: VisualizationSpec;
  samples: Record<string, VizSegments>;
  markers: VizMarker[];
  parameter_milestones?: VizParameterMilestone[];
  analysis: VizAnalysis;
  errors: string[];
}

export interface SavedVisualization {
  id: number;
  owner_id: number | null;
  title: string;
  spec: VisualizationSpec;
  visibility: VizVisibility;
  source: string;
  problem_hash?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export const DEFAULT_VIEWPORT: VizViewport = { x: [-10, 10], y: [-8, 8] };

const MARKER_COLORS: Record<string, string> = {
  root: "#dc2626",
  vertex: "#7c3aed",
  intercept: "#0891b2",
  intersection: "#ea580c",
  max: "#9333ea",
  min: "#0d9488",
  point: "#dc2626",
};

export function markerColorFor(kind: string): string {
  return MARKER_COLORS[kind] ?? MARKER_COLORS.point;
}

export function normalizeVizExpression(
  patch: Partial<VizExpression> & { id: string }
): VizExpression {
  return {
    kind: "explicit",
    expression: "",
    x_expression: "cos(t)",
    y_expression: "sin(t)",
    z_expression: "",
    domain: null,
    t_range: [0, Math.PI * 2],
    theta_range: [0, Math.PI * 2],
    u_range: null,
    v_range: null,
    inequality: ">=",
    color: "#4f46e5",
    visible: true,
    weight: 2.5,
    label: "",
    ...patch,
  };
}

export function emptyVisualizationSpec(): VisualizationSpec {
  return {
    version: "1.0",
    template: "",
    title: "",
    kind: "graph2d",
    expressions: [],
    parameters: [],
    viewport: { x: [-10, 10], y: [-8, 8] },
    markers: [],
    parameter_milestones: [],
    analysis: {},
    geometry: {},
    step_ids: [],
    caption: "",
    source: "manual",
  };
}

function markerKindForLabel(label: string): string {
  const lowered = label.toLowerCase();
  if (lowered.includes("nghi")) return "root";
  if (lowered.includes("đỉnh") || lowered.includes("dinh") || lowered.includes("vertex")) {
    return "vertex";
  }
  if (lowered.includes("giao")) return "intersection";
  return "point";
}

/**
 * Adapter tương thích ngược: chuyển `SolutionGraph` cũ (backend /solution.graph)
 * sang `VisualizationSpec v1` để render bằng VisualizationCard.
 */
export function specFromLegacyGraph(
  graph: SolutionGraph | null | undefined,
  options: { title?: string; stepIds?: string[] } = {}
): VisualizationSpec | null {
  if (!graph || typeof graph.expression !== "string" || !graph.expression.trim()) {
    return null;
  }
  const x0 = Number(graph.x_range?.[0]);
  const x1 = Number(graph.x_range?.[1]);
  const y0 = Number(graph.y_range?.[0]);
  const y1 = Number(graph.y_range?.[1]);
  const viewport: VizViewport = {
    x: Number.isFinite(x0) && Number.isFinite(x1) && x1 > x0 ? [x0, x1] : [-10, 10],
    y: Number.isFinite(y0) && Number.isFinite(y1) && y1 > y0 ? [y0, y1] : [-8, 8],
  };
  const markers: VizMarker[] = [];
  for (const point of graph.points ?? []) {
    const x = Number(point?.x);
    const y = Number(point?.y);
    if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
    const label = point.label || "Điểm";
    const kind = markerKindForLabel(label);
    markers.push({ x, y, label, kind, color: markerColorFor(kind) });
  }
  return {
    version: "1.0",
    template: "legacy_solution_graph",
    title: options.title || "Đồ thị hàm số",
    kind: "graph2d",
    expressions: [
      normalizeVizExpression({
        id: "f1",
        kind: "explicit",
        expression: graph.expression,
        color: "#4f46e5",
        weight: 2.5,
      }),
    ],
    parameters: [],
    viewport,
    markers,
    parameter_milestones: [],
    analysis: {},
    geometry: {},
    step_ids: options.stepIds ?? [],
    caption: "",
    source: "solution",
  };
}

/** Kiểm tra tối thiểu phía client; backend vẫn là nơi kiểm chứng cuối cùng. */
export function isVisualizationSpec(value: unknown): value is VisualizationSpec {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<VisualizationSpec>;
  return (
    candidate.version === "1.0" &&
    typeof candidate.kind === "string" &&
    Array.isArray(candidate.expressions) &&
    candidate.viewport !== undefined &&
    typeof candidate.viewport === "object"
  );
}
