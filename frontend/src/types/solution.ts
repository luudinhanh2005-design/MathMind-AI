/** Hợp đồng dữ liệu lời giải từng bước do backend trả về. */

import type { VisualizationSpec } from "./visualization";

export interface SolutionStep {
  id: string;
  order: number;
  title: string;
  body: string;
  math: string[];
  kind: string;
  concept: string;
  hints: string[];
  /** Đoạn LaTeX cần tô đỏ (chỗ dễ sai) — backend tính sẵn. */
  emphasis?: string[];
  /** Cảnh báo bước có dấu hiệu sai do backend kiểm chứng. */
  warning?: string;
}

export interface SolutionGraphPoint {
  x: number;
  y: number;
  label?: string;
}

export interface SolutionGraph {
  expression: string;
  x_range: [number, number];
  y_range: [number, number];
  samples: [number, number][];
  points: SolutionGraphPoint[];
}

export interface SolverSolution {
  topic: string;
  topic_label: string;
  title: string;
  source: "sympy" | "model" | "mixed" | string;
  steps: SolutionStep[];
  conclusion: string;
  graph?: SolutionGraph | null;
  /** Visualization spec v1 do backend dựng + SymPy kiểm chứng. */
  visualizations?: VisualizationSpec[];
  /** Mẹo nhẩm nghiệm nhanh do backend tính bằng SymPy. */
  shortcuts?: string[];
}

export interface VerificationCheckItem {
  rule_id: string;
  status: string;
  message: string;
  source?: string;
}

export interface VerificationChecklistGroup {
  key: string;
  name: string;
  label: string;
  status: "pass" | "fail" | "unknown" | "na" | string;
  detail: string;
  items: VerificationCheckItem[];
}

export interface SolverTutorMessage {
  stepId: string;
  role: "user" | "assistant";
  text: string;
}

export const PRACTICE_TOPIC_BY_SOLUTION: Record<string, string> = {
  arithmetic: "Số học",
  number_theory: "Số học",
  algebra: "Đại số",
  geometry: "Hình học",
  probability: "Tổ hợp & Xác suất",
  calculus: "Lượng giác & Giải tích",
  precalculus_graph: "Lượng giác & Giải tích",
  advanced_multistep: "Đại số",
};

export function isValidSolution(value: unknown): value is SolverSolution {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<SolverSolution>;
  return (
    typeof candidate.title === "string" &&
    Array.isArray(candidate.steps) &&
    candidate.steps.length > 0 &&
    candidate.steps.every(
      (step) =>
        step &&
        typeof step === "object" &&
        typeof (step as SolutionStep).title === "string" &&
        Array.isArray((step as SolutionStep).math)
    )
  );
}
