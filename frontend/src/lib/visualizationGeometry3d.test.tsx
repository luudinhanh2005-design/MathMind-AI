import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../context/APIContext";
import { Geometry3DBuilder } from "../components/visualization/Geometry3DBuilder";
import {
  buildGeometry3DFromInputs,
  emptyElementInput,
  emptyPointInput,
  geometryInputsFromSpec,
  type GeoElementInput,
  type GeoPointInput,
} from "./visualizationGeometry3d";

function point(id: string, x: string, y: string, z: string): GeoPointInput {
  return { id, label: id, x, y, z, color: "#f59e0b" };
}

function element(patch: Partial<GeoElementInput>): GeoElementInput {
  return { ...emptyElementInput("segment"), ...patch };
}

describe("buildGeometry3DFromInputs", () => {
  it("dựng hình chóp từ điểm và khối đa diện", () => {
    const points = [
      point("A", "-2", "-2", "0"),
      point("B", "2", "-2", "0"),
      point("C", "2", "2", "0"),
      point("D", "-2", "2", "0"),
      point("S", "0", "0", "3.2"),
    ];
    const elements = [
      element({
        type: "polyhedron",
        faces: "A,B,C,D\nS,A,B\nS,B,C\nS,C,D\nS,D,A",
      }),
    ];
    const { geometry, errors } = buildGeometry3DFromInputs(points, elements);
    expect(errors).toEqual([]);
    const geoPoints = geometry.points as Record<string, unknown>[];
    expect(geoPoints).toHaveLength(5);
    expect(geoPoints[4]).toMatchObject({ id: "S", x: 0, y: 0, z: 3.2, label: "S" });
    const geoElements = geometry.elements as Record<string, unknown>[];
    expect(geoElements[0].type).toBe("polyhedron");
    expect(geoElements[0].faces).toHaveLength(5);
    expect(geoElements[0].faces).toEqual([
      ["A", "B", "C", "D"],
      ["S", "A", "B"],
      ["S", "B", "C"],
      ["S", "C", "D"],
      ["S", "D", "A"],
    ]);
  });

  it("dựng các khối cơ bản với tâm là mã điểm hoặc toạ độ", () => {
    const points = [point("O", "0", "0", "0")];
    const elements = [
      element({ type: "sphere", center: "O", radius: "2" }),
      element({ type: "cylinder", center: "1,0,0", radius: "1", height: "3" }),
      element({ type: "cone", center: "2,0,0", radius: "1", height: "2" }),
      element({ type: "box", center: "O", size: "2,3,4" }),
      element({ type: "vector", points: "O,P" }),
      element({ type: "label", text: "O", position: "0,0,3" }),
    ];
    const { geometry, errors } = buildGeometry3DFromInputs(points, elements);
    expect(errors).toEqual([]);
    const geoElements = geometry.elements as Record<string, unknown>[];
    expect(geoElements[0]).toMatchObject({ type: "sphere", center: "O", radius: 2 });
    expect(geoElements[1]).toMatchObject({
      type: "cylinder",
      center: [1, 0, 0],
      radius: 1,
      height: 3,
    });
    expect(geoElements[3]).toMatchObject({
      type: "box",
      center: "O",
      size: [2, 3, 4],
    });
    expect(geoElements[4]).toMatchObject({ type: "vector", pointIds: ["O", "P"] });
    expect(geoElements[5]).toMatchObject({
      type: "label",
      text: "O",
      position: [0, 0, 3],
    });
  });

  it("báo lỗi khi thiếu dữ liệu hoặc số không hợp lệ", () => {
    const noData = buildGeometry3DFromInputs([], []);
    expect(noData.errors[0]).toContain("ít nhất một điểm");

    const badPoints = buildGeometry3DFromInputs(
      [emptyPointInput(0), point("A", "abc", "0", "0"), point("A", "1", "2", "3")],
      []
    );
    expect(badPoints.errors.some((item) => item.includes("thiếu mã điểm"))).toBe(true);
    expect(badPoints.errors.some((item) => item.includes("phải là số"))).toBe(true);
    expect(badPoints.errors.some((item) => item.includes("bị trùng"))).toBe(true);

    const badElements = buildGeometry3DFromInputs(
      [point("A", "0", "0", "0")],
      [
        element({ type: "segment", points: "A" }),
        element({ type: "polygon", points: "A,B" }),
        element({ type: "polyhedron", faces: "A,B" }),
        element({ type: "sphere", center: "0,0,0", radius: "-1" }),
        element({ type: "cylinder", center: "0,0,0", radius: "1", height: "0" }),
        element({ type: "box", center: "0,0,0", size: "2,3" }),
        element({ type: "label", text: "", position: "0,0,0" }),
      ]
    );
    expect(badElements.errors.length).toBeGreaterThanOrEqual(7);
    expect(badElements.errors.some((item) => item.includes("đúng 2 điểm"))).toBe(true);
    expect(badElements.errors.some((item) => item.includes("ít nhất 3 điểm"))).toBe(true);
    expect(badElements.errors.some((item) => item.includes("Bán kính"))).toBe(true);
    expect(badElements.errors.some((item) => item.includes("Chiều cao"))).toBe(true);
    expect(badElements.errors.some((item) => item.includes("3 số"))).toBe(true);
    expect(badElements.errors.some((item) => item.includes("thiếu nội dung"))).toBe(true);

    const badCenter = buildGeometry3DFromInputs(
      [],
      [element({ type: "sphere", center: "2", radius: "1" })]
    );
    expect(badCenter.errors.some((item) => item.includes("Tâm Phần tử thứ 1"))).toBe(true);
  });

  it("đổi geometry preset sang form rồi dựng lại giữ nguyên dữ liệu", () => {
    const preset = {
      points: [
        { id: "A", x: 0, y: 0, z: 0, label: "A" },
        { id: "B", x: 1, y: 0, z: 0, label: "B" },
      ],
      elements: [
        { type: "segment", pointIds: ["A", "B"], color: "#60a5fa" },
        { type: "sphere", center: [0, 0, 0], radius: 2, color: "#f472b6" },
        { type: "label", text: "O", position: [0, 0, 1] },
      ],
    };
    const inputs = geometryInputsFromSpec(preset);
    expect(inputs.points).toHaveLength(2);
    expect(inputs.elements[0]).toMatchObject({ type: "segment", points: "A,B" });
    expect(inputs.elements[1]).toMatchObject({ type: "sphere", center: "0,0,0", radius: "2" });
    const { geometry, errors } = buildGeometry3DFromInputs(
      inputs.points,
      inputs.elements
    );
    expect(errors).toEqual([]);
    const elements = geometry.elements as Record<string, unknown>[];
    expect(elements[0]).toMatchObject({ type: "segment", pointIds: ["A", "B"] });
    expect(elements[1]).toMatchObject({
      type: "sphere",
      center: [0, 0, 0],
      radius: 2,
    });
  });
});

describe("Geometry3DBuilder", () => {
  it("hiển thị điểm và phần tử hiện có", () => {
    const points = [point("A", "0", "0", "0"), point("S", "0", "0", "3")];
    const elements = [
      {
        ...element({ type: "segment", points: "A,S" }),
      },
    ];
    const html = renderToStaticMarkup(
      <APIProvider>
        <Geometry3DBuilder
          points={points}
          elements={elements}
          onPointsChange={() => {}}
          onElementsChange={() => {}}
        />
      </APIProvider>
    );
    expect(html).toContain('data-testid="geometry3d-builder"');
    expect(html).toContain("Điểm (2)");
    expect(html).toContain("Phần tử (1)");
    expect(html).toContain('aria-label="Mã điểm 1"');
    expect(html).toContain('aria-label="z điểm 2"');
    expect(html).toContain('aria-label="Loại phần tử 1"');
    expect(html).toContain('aria-label="Điểm của phần tử 1"');
    expect(html).toContain("Thêm điểm");
    expect(html).toContain("Thêm phần tử");
  });
});
