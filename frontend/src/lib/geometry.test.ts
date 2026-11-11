import { describe, expect, it } from "vitest";
import {
  angleAt,
  distance,
  lineIntersection,
  midpoint,
  pointInPolygon,
  pointSegmentDistance,
  polygonArea,
  polygonPerimeter,
  snapPoint,
} from "./geometry";

const A = { x: 0, y: 0 };
const B = { x: 4, y: 0 };
const C = { x: 0, y: 3 };

describe("geometry math", () => {
  it("tính khoảng cách và trung điểm", () => {
    expect(distance(A, B)).toBeCloseTo(4);
    expect(midpoint(A, B)).toEqual({ x: 2, y: 0 });
  });

  it("khoảng cách từ điểm đến đoạn", () => {
    expect(pointSegmentDistance({ x: 2, y: 3 }, A, B)).toBeCloseTo(3);
    expect(pointSegmentDistance({ x: -2, y: 0 }, A, B)).toBeCloseTo(2);
  });

  it("giao điểm hai đường thẳng", () => {
    const hit = lineIntersection(A, B, { x: 1, y: -1 }, { x: 1, y: 1 });
    expect(hit).not.toBeNull();
    expect(hit!.x).toBeCloseTo(1);
    expect(hit!.y).toBeCloseTo(0);
    expect(lineIntersection(A, B, { x: 0, y: 1 }, { x: 1, y: 1 })).toBeNull();
  });

  it("tính góc tại đỉnh", () => {
    expect(angleAt(B, A, C)).toBeCloseTo(90, 6);
    expect(angleAt(A, B, C)).toBeCloseTo(36.8698976, 4);
  });

  it("diện tích và chu vi đa giác", () => {
    expect(polygonArea([A, B, C])).toBeCloseTo(6);
    expect(polygonPerimeter([A, B, C])).toBeCloseTo(12);
  });

  it("kiểm tra điểm trong đa giác", () => {
    expect(pointInPolygon({ x: 1, y: 1 }, [A, B, C])).toBe(true);
    expect(pointInPolygon({ x: 5, y: 5 }, [A, B, C])).toBe(false);
  });

  it("snap về lưới hoặc điểm gần nhất", () => {
    const snappedGrid = snapPoint({ x: 1.24, y: -0.72 }, { grid: true, gridStep: 0.5 });
    expect(snappedGrid.point.x).toBeCloseTo(1.0);
    expect(snappedGrid.point.y).toBeCloseTo(-0.5);

    const snappedPoint = snapPoint(
      { x: 0.2, y: 0.1 },
      { grid: true, points: [{ id: "p1", x: 0, y: 0 }], threshold: 0.5 }
    );
    expect(snappedPoint.snappedTo).toBe("p1");
    expect(snappedPoint.point).toEqual({ x: 0, y: 0 });
  });
});
