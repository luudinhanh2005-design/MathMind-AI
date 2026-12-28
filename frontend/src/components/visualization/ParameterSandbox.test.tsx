import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../../context/APIContext";
import { VisualizationCard } from "./VisualizationCard";
import {
  activeMilestones,
  clampParameter,
  evaluateVisualizationLocally,
  hasParameterMilestones,
} from "../../lib/visualization";
import {
  emptyVisualizationSpec,
  normalizeVizExpression,
  type VisualizationSpec,
} from "../../types/visualization";

function makeMilestoneSpec(overrides: Partial<VisualizationSpec> = {}): VisualizationSpec {
  return {
    ...emptyVisualizationSpec(),
    title: "Biện luận tham số m",
    caption: "Kéo m để xem số nghiệm thay đổi.",
    expressions: [
      normalizeVizExpression({ id: "f1", expression: "m + x^2 - 2*x" }),
    ],
    parameters: [
      { name: "m", value: 0, min: -1, max: 3, step: 0.05, label: "Tham số m" },
    ],
    viewport: { x: [-2, 4], y: [-4, 10] },
    parameter_milestones: [
      {
        name: "m",
        value: 1,
        label: "m = 1",
        note: "Δ = 0: phương trình có nghiệm kép x = 1 (parabol tiếp xúc trục hoành).",
        kind: "boundary",
        x: 1,
        y: 0,
        color: "#f59e0b",
      },
    ],
    analysis: { verified_by: "sympy" },
    source: "sympy_parameter",
    ...overrides,
  };
}

describe("Phần 3 — tham số m và mốc phát sáng", () => {
  it("nhận biết spec có mốc tham số và tìm mốc đang hoạt động", () => {
    const spec = makeMilestoneSpec();
    expect(hasParameterMilestones([spec])).toBe(true);
    expect(hasParameterMilestones([emptyVisualizationSpec()])).toBe(false);
    expect(activeMilestones(spec, { m: 1 })).toHaveLength(1);
    expect(activeMilestones(spec, { m: 1.001 })).toHaveLength(0);
    expect(activeMilestones(spec, { m: 0.5 })).toHaveLength(0);
  });

  it("thanh trượt bắt dính vào mốc khi kéo gần", () => {
    const parameter = { name: "m", value: 0, min: -1, max: 3, step: 0.05 };
    expect(clampParameter(parameter, 0.98, [1])).toBe(1);
    expect(clampParameter(parameter, 1.0, [1])).toBe(1);
    expect(clampParameter(parameter, 0.5, [1])).toBe(0.5);
    // Bước 0.1, mốc lẻ 0.333 vẫn bắt dính khi kéo gần.
    const coarse = { name: "m", value: 0, min: -1, max: 3, step: 0.1 };
    expect(clampParameter(coarse, 0.32, [0.333])).toBe(0.333);
    expect(clampParameter(coarse, 0.7, [0.333])).toBe(0.7);
  });

  it("evaluator cục bộ chỉ thêm marker phát sáng khi đúng mốc", () => {
    const spec = makeMilestoneSpec();
    const active = evaluateVisualizationLocally(spec, { m: 1 });
    const glowing = active.markers.filter((marker) => marker.highlight);
    expect(glowing).toHaveLength(1);
    expect(glowing[0].kind).toBe("milestone");
    expect(glowing[0].label).toBe("m = 1");
    expect(glowing[0].x).toBe(1);
    expect(glowing[0].y).toBe(0);
    expect(glowing[0].note).toContain("Δ = 0");

    const inactive = evaluateVisualizationLocally(spec, { m: 0 });
    expect(inactive.markers.filter((marker) => marker.highlight)).toHaveLength(0);
  });

  it("thẻ hình hiện chip mốc, nút Chạy thử và chú thích khi đúng mốc", () => {
    const spec = makeMilestoneSpec();
    const html = renderToStaticMarkup(
      <APIProvider>
        <VisualizationCard spec={spec} />
      </APIProvider>
    );
    expect(html).toContain("Chạy thử");
    expect(html).toContain("Mốc đặc biệt:");
    expect(html).toContain("m = 1");
    expect(html).toContain('aria-pressed="false"');
    expect(html).not.toContain('role="status"');

    const activeHtml = renderToStaticMarkup(
      <APIProvider>
        <VisualizationCard spec={spec} initialParameters={{ m: 1 }} />
      </APIProvider>
    );
    expect(activeHtml).toContain('aria-pressed="true"');
    expect(activeHtml).toContain('role="status"');
    expect(activeHtml).toContain("Δ = 0: phương trình có nghiệm kép x = 1");
    expect(activeHtml).toContain("viz-milestone-chip-active");
  });

  it("spec không có mốc thì không hiện nút Chạy thử hay chip mốc", () => {
    const spec = makeMilestoneSpec({ parameter_milestones: [] });
    const html = renderToStaticMarkup(
      <APIProvider>
        <VisualizationCard spec={spec} />
      </APIProvider>
    );
    expect(html).not.toContain("Chạy thử");
    expect(html).not.toContain("Mốc đặc biệt:");
  });
});
