import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../../context/APIContext";
import Graph3DCanvas from "./Graph3DCanvas";
import { VisualizationCard } from "./VisualizationCard";
import { ResultPanel } from "../practice/ResultPanel";
import { isQuadraticSpecs } from "../../lib/visualizationCore";
import {
  emptyVisualizationSpec,
  normalizeVizExpression,
} from "../../types/visualization";
import type { VisualizationSpec } from "../../types/visualization";
import type { GeneratedQuestion, GradeResult } from "../../types/practice";

function spec3d(overrides: Partial<VisualizationSpec> = {}): VisualizationSpec {
  return {
    ...emptyVisualizationSpec(),
    kind: "graph3d",
    title: "Mặt paraboloid",
    expressions: [
      normalizeVizExpression({ id: "f1", kind: "explicit", expression: "x^2 + y^2" }),
    ],
    analysis: { verified_by: "sympy", is_surface: true, z_min: 0, z_max: 8 },
    source: "from_expression",
    ...overrides,
  };
}

function renderWithProviders(node: React.ReactNode) {
  return renderToStaticMarkup(<APIProvider>{node}</APIProvider>);
}

describe("Phase 3/4 UI", () => {
  it("Graph3DCanvas hiển thị fallback khi không có WebGL", () => {
    const html = renderToStaticMarkup(
      <Graph3DCanvas
        spec={spec3d()}
        samples={{ f1: [[[0, 0, 0]]] }}
        markers={[{ x: 0, y: 0, z: 0, label: "O", kind: "point", color: "#dc2626" }]}
      />
    );
    expect(html).toContain('data-testid="graph3d-fallback"');
    expect(html).toContain("Chưa hiển thị được mặt 3D");
    expect(html).toContain("z = x^2 + y^2");
  });

  it("VisualizationCard nhận diện hình 3D và nguồn AI đã kiểm chứng", () => {
    const html = renderWithProviders(
      <VisualizationCard
        spec={spec3d({ caption: "Mặt paraboloid", source: "ai_verified" })}
        height={300}
      />
    );
    expect(html).toContain("Mặt paraboloid");
    expect(html).toContain("Đã kiểm chứng bằng SymPy · kéo để xoay mặt 3D");
    expect(html).toContain("gợi ý AI đã kiểm chứng");
  });

  it("ResultPanel render đồ thị sau khi đã trả lời câu hỏi", () => {
    const question: GeneratedQuestion = {
      question_id: "q1",
      question: "Cho hàm số y = x^2 - 3x + 2. Tìm giá trị nhỏ nhất.",
      question_type: "tu_luan",
      topic: "Đại số",
      difficulty: "Trung bình",
      options: [],
      verified: true,
      source: "bank",
    };
    const result: GradeResult = {
      attempt_id: 1,
      is_correct: true,
      score: 10,
      reason: "Đúng",
      solution: "Lời giải",
      correct_answer: "-1/4",
      source: "deterministic",
      xp_awarded: 30,
      total_xp: 30,
      level: 1,
      visualizations: [
        {
          ...emptyVisualizationSpec(),
          title: "Đồ thị y = x² − 3x + 2",
          expressions: [
            normalizeVizExpression({ id: "f1", expression: "x^2 - 3x + 2" }),
          ],
          markers: [
            { x: 1, y: 0, label: "Nghiệm", kind: "root", color: "#dc2626" },
          ],
        },
      ],
    };
    const html = renderWithProviders(
      <ResultPanel question={question} result={result} isLast onNext={() => {}} />
    );
    expect(html).toContain('data-testid="practice-visualizations"');
    expect(html).toContain("Đồ thị y = x² − 3x + 2");
    expect(html).toContain("Nghiệm x = 1");
  });

  it("isQuadraticSpecs chỉ nhận đồ thị có x bình phương", () => {
    const quadratic = spec3d({
      kind: "graph2d",
      expressions: [normalizeVizExpression({ id: "f1", expression: "x^2 - 3x + 2" })],
    });
    const linear = spec3d({
      kind: "graph2d",
      expressions: [normalizeVizExpression({ id: "f1", expression: "2*x + 1" })],
    });
    expect(isQuadraticSpecs([quadratic])).toBe(true);
    expect(isQuadraticSpecs([linear])).toBe(false);
    expect(isQuadraticSpecs([])).toBe(false);
  });
});
