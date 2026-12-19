import { describe, expect, it } from "vitest";
import {
  clampParameter,
  evaluateVisualizationLocally,
  highlightKindsForStep,
  markerSummary,
  parameterScope,
} from "./visualization";
import {
  emptyVisualizationSpec,
  markerColorFor,
  normalizeVizExpression,
  specFromLegacyGraph,
  type VisualizationSpec,
} from "../types/visualization";

function makeSpec(overrides: Partial<VisualizationSpec> = {}): VisualizationSpec {
  const base = emptyVisualizationSpec();
  return {
    ...base,
    title: "Test",
    expressions: [normalizeVizExpression({ id: "f1", expression: "x^2 - 2*x - 3" })],
    ...overrides,
  };
}

describe("visualization local evaluator", () => {
  it("tính mẫu parabol và marker nghiệm/đỉnh/giao Oy", () => {
    const spec = makeSpec();
    const result = evaluateVisualizationLocally(spec);
    const segments = result.samples.f1 ?? [];
    expect(segments.length).toBeGreaterThan(0);
    expect(segments[0].length).toBeGreaterThan(50);

    const roots = result.markers.filter((m) => m.kind === "root").map((m) => m.x);
    expect(roots).toHaveLength(2);
    expect(roots[0]).toBeCloseTo(-1, 2);
    expect(roots[1]).toBeCloseTo(3, 2);

    const vertex = result.markers.find((m) => m.kind === "vertex");
    expect(vertex).toBeTruthy();
    expect(vertex!.x).toBeCloseTo(1, 2);
    expect(vertex!.y).toBeCloseTo(-4, 2);

    const intercept = result.markers.find((m) => m.kind === "intercept");
    expect(intercept).toBeTruthy();
    expect(intercept!.y).toBeCloseTo(-3, 2);
  });

  it("kéo tham số a làm đổi bề lõm, nghiệm và mẫu đồ thị", () => {
    const spec = makeSpec({
      expressions: [
        normalizeVizExpression({ id: "f1", expression: "a*x^2 - 4" }),
      ],
      parameters: [
        { name: "a", value: 1, min: -5, max: 5, step: 0.1 },
      ],
    });
    const up = evaluateVisualizationLocally(spec);
    const rootsUp = up.markers.filter((m) => m.kind === "root").map((m) => m.x);
    expect(rootsUp).toHaveLength(2);
    expect(rootsUp[0]).toBeCloseTo(-2, 2);
    expect(rootsUp[1]).toBeCloseTo(2, 2);

    const down = evaluateVisualizationLocally(spec, { a: -1 });
    expect(down.markers.filter((m) => m.kind === "root")).toHaveLength(0);
    const vertexDown = down.markers.find((m) => m.kind === "vertex");
    expect(vertexDown).toBeTruthy();
    expect(vertexDown!.y).toBeCloseTo(-4, 2);
    const upSegment = up.samples.f1[0];
    const downSegment = down.samples.f1[0];
    const upAtOne = upSegment.find((p) => Math.abs(p[0] - 1) < 0.05);
    const downAtOne = downSegment.find((p) => Math.abs(p[0] - 1) < 0.05);
    expect(upAtOne && downAtOne).toBeTruthy();
    expect(upAtOne![1]).toBeCloseTo(-3, 1);
    expect(downAtOne![1]).toBeCloseTo(-5, 1);
    const downAtZero = downSegment.find((p) => Math.abs(p[0]) < 0.05);
    const upAtZero = upSegment.find((p) => Math.abs(p[0]) < 0.05);
    expect(downAtZero && upAtZero).toBeTruthy();
    expect(downAtZero![1]).toBeCloseTo(-4, 1);
    expect(upAtZero![1]).toBeCloseTo(-4, 1);
  });

  it("vẽ được đường tròn ẩn từ phương trình", () => {
    const spec = makeSpec({
      expressions: [
        normalizeVizExpression({
          id: "c1",
          kind: "implicit",
          expression: "x^2 + y^2 = 9",
        }),
      ],
    });
    const result = evaluateVisualizationLocally(spec);
    const segments = result.samples.c1 ?? [];
    expect(segments.length).toBeGreaterThan(30);
    for (const segment of segments.slice(0, 20)) {
      for (const [x, y] of segment) {
        expect(Math.hypot(x, y)).toBeGreaterThan(2.7);
        expect(Math.hypot(x, y)).toBeLessThan(3.3);
      }
    }
  });

  it("vẽ được tham số, cực và bất phương trình", () => {
    const parametric = makeSpec({
      expressions: [
        normalizeVizExpression({
          id: "p1",
          kind: "parametric",
          expression: "",
          x_expression: "3*cos(t)",
          y_expression: "3*sin(t)",
        }),
      ],
    });
    expect(evaluateVisualizationLocally(parametric).samples.p1.length).toBeGreaterThan(0);

    const polar = makeSpec({
      expressions: [
        normalizeVizExpression({
          id: "r1",
          kind: "polar",
          expression: "3*sin(2*theta)",
        }),
      ],
    });
    expect(evaluateVisualizationLocally(polar).samples.r1.length).toBeGreaterThan(0);

    const inequality = makeSpec({
      expressions: [
        normalizeVizExpression({
          id: "i1",
          kind: "inequality",
          expression: "x^2 - 1",
          inequality: ">=",
        }),
      ],
    });
    const inequalityResult = evaluateVisualizationLocally(inequality);
    expect(inequalityResult.samples.i1.length).toBeGreaterThan(0);
    expect(inequalityResult.markers.some((m) => m.kind === "root")).toBe(true);
  });

  it("hợp nhất marker gắn step_id từ spec", () => {
    const spec = makeSpec({
      markers: [
        {
          x: 99,
          y: 0,
          label: "Điểm tự đặt",
          kind: "custom",
          color: markerColorFor("point"),
          step_id: "step-2",
        },
      ],
    });
    const result = evaluateVisualizationLocally(spec);
    expect(result.markers.some((m) => m.label === "Điểm tự đặt")).toBe(true);
  });

  it("clamp tham số theo min/max/step", () => {
    const param = { name: "a", value: 1, min: -2, max: 2, step: 0.25 };
    expect(clampParameter(param, 10)).toBe(2);
    expect(clampParameter(param, -10)).toBe(-2);
    expect(clampParameter(param, 0.31)).toBe(0.25);
    expect(parameterScope({ parameters: [param] }, { a: 1.5 })).toEqual({ a: 1.5 });
  });

  it("gợi ý marker theo nội dung bước giải", () => {
    expect(highlightKindsForStep("Tìm nghiệm của phương trình")?.has("root")).toBe(true);
    const vertexKinds = highlightKindsForStep("Xác định tọa độ đỉnh parabol");
    expect(vertexKinds?.has("vertex")).toBe(true);
    expect(highlightKindsForStep("Bước tính toán")?.size ?? 0).toBe(0);
    expect(
      markerSummary({ x: 1, y: -4, label: "Đỉnh", kind: "vertex", color: "#000000" })
    ).toContain("Đỉnh (1; -4)");
  });
});

describe("legacy SolutionGraph adapter", () => {
  it("chuyển đổi graph cũ sang spec v1 và giữ điểm đánh dấu", () => {
    const spec = specFromLegacyGraph(
      {
        expression: "2*x^2 - 5*x + 2",
        x_range: [-1, 3],
        y_range: [-2, 6],
        samples: [
          [0, 2],
          [1, -1],
          [2, 0],
        ],
        points: [
          { x: 1.25, y: -1.125, label: "Đỉnh" },
          { x: 0.5, y: 0, label: "Nghiệm" },
        ],
      },
      { title: "Lời giải PT bậc 2", stepIds: ["s1", "s2"] }
    );
    expect(spec).toBeTruthy();
    expect(spec!.title).toBe("Lời giải PT bậc 2");
    expect(spec!.expressions[0].expression).toBe("2*x^2 - 5*x + 2");
    expect(spec!.viewport.x).toEqual([-1, 3]);
    expect(spec!.step_ids).toEqual(["s1", "s2"]);
    expect(spec!.markers.map((m) => m.kind)).toEqual(["vertex", "root"]);

    const evaluated = evaluateVisualizationLocally(spec!);
    expect(evaluated.samples.f1.length).toBeGreaterThan(0);
    const root = evaluated.markers.find((m) => m.kind === "root" && Math.abs(m.x - 0.5) < 0.2);
    expect(root).toBeTruthy();
  });

  it("trả null với dữ liệu rỗng", () => {
    expect(specFromLegacyGraph(null)).toBeNull();
    expect(specFromLegacyGraph({ expression: "" } as never)).toBeNull();
  });
});
