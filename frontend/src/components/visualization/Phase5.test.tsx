import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../../context/APIContext";
import Graph3DCanvas from "./Graph3DCanvas";
import { VisualizationCard } from "./VisualizationCard";
import {
  emptyVisualizationSpec,
  normalizeVizExpression,
} from "../../types/visualization";
import type { VisualizationSpec } from "../../types/visualization";

function renderWithProviders(node: React.ReactNode) {
  return renderToStaticMarkup(<APIProvider>{node}</APIProvider>);
}

describe("Giai đoạn 1 mở rộng 3D", () => {
  it("Graph3DCanvas dự phòng đường cong 3D khi không có WebGL", () => {
    const spec: VisualizationSpec = {
      ...emptyVisualizationSpec(),
      kind: "graph3d",
      title: "Đường xoắn ốc",
      expressions: [
        normalizeVizExpression({
          id: "f1",
          kind: "parametric",
          x_expression: "2*cos(t)",
          y_expression: "2*sin(t)",
          z_expression: "0.5*t",
        }),
      ],
    };
    const html = renderToStaticMarkup(
      <Graph3DCanvas
        spec={spec}
        samples={{ f1: [[[2, 0, 0], [1, 1.7, 1.5]]] }}
        markers={[]}
      />
    );
    expect(html).toContain('data-testid="graph3d-fallback"');
    expect(html).toContain("(2*cos(t), 2*sin(t), 0.5*t)");
  });

  it("Graph3DCanvas dự phòng mặt tham số và mặt ẩn", () => {
    const surface: VisualizationSpec = {
      ...emptyVisualizationSpec(),
      kind: "graph3d",
      expressions: [
        normalizeVizExpression({
          id: "f1",
          kind: "parametric_surface",
          x_expression: "3*cos(u)*sin(v)",
          y_expression: "3*sin(u)*sin(v)",
          z_expression: "3*cos(v)",
        }),
      ],
    };
    const surfaceHtml = renderToStaticMarkup(
      <Graph3DCanvas
        spec={surface}
        samples={{ f1: [[[0, 0, 3], [0, 1, 2]]] }}
        markers={[]}
      />
    );
    expect(surfaceHtml).toContain("(3*cos(u)*sin(v), 3*sin(u)*sin(v), 3*cos(v))");

    const implicit: VisualizationSpec = {
      ...emptyVisualizationSpec(),
      kind: "graph3d",
      expressions: [
        normalizeVizExpression({
          id: "f1",
          kind: "implicit",
          expression: "x^2 + y^2 + z^2 = 9",
        }),
      ],
    };
    const implicitHtml = renderToStaticMarkup(
      <Graph3DCanvas
        spec={implicit}
        samples={{ f1: [[[3, 0, 0], [0, 3, 0], [0, 0, 3]]] }}
        markers={[]}
      />
    );
    expect(implicitHtml).toContain("x^2 + y^2 + z^2 = 9");
  });

  it("Graph3DCanvas dự phòng hình khối 3D khi không có WebGL", () => {
    const solid: VisualizationSpec = {
      ...emptyVisualizationSpec(),
      kind: "geometry3d",
      title: "Hình chóp S.ABCD",
      geometry: {
        points: [
          { id: "A", x: 0, y: 0, z: 0, label: "A" },
          { id: "S", x: 0, y: 0, z: 3, label: "S" },
        ],
        elements: [{ type: "segment", pointIds: ["A", "S"] }],
      },
      analysis: { verified_by: "geometry3d", dimension: 3 },
    };
    const html = renderToStaticMarkup(
      <Graph3DCanvas spec={solid} samples={{}} markers={[]} />
    );
    expect(html).toContain('data-testid="graph3d-fallback"');
    expect(html).toContain("Chưa hiển thị được hình 3D");
  });

  it("VisualizationCard nhận diện hình khối 3D", () => {
    const solid: VisualizationSpec = {
      ...emptyVisualizationSpec(),
      kind: "geometry3d",
      title: "Hình chóp S.ABCD",
      geometry: {
        points: [{ id: "A", x: 0, y: 0, z: 0, label: "A" }],
        elements: [],
      },
      analysis: { verified_by: "geometry3d", dimension: 3 },
    };
    const html = renderWithProviders(
      <VisualizationCard spec={solid} height={300} />
    );
    expect(html).toContain("Hình chóp S.ABCD");
    expect(html).toContain("Hình khối 3D · kéo để xoay");
  });
});
