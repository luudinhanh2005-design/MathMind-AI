import * as THREE from "three";
import { describe, expect, it } from "vitest";
import {
  applyDragToGeometry,
  collectDragHandles,
  mathToThree,
  pickDragHandle,
  positionForDrag,
  threeToMath,
  validateGeometry3DLocal,
  type DragHandle,
} from "./geometry3dDrag";

function makeCamera(): THREE.PerspectiveCamera {
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 200);
  camera.position.set(7, 6, 9);
  camera.lookAt(0, 0, 0);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
  return camera;
}

describe("geometry3dDrag — chuyển toạ độ", () => {
  it("đổi toán ↔ three bằng cách hoán đổi y và z", () => {
    expect(mathToThree(1, 2, 3)).toEqual([1, 3, 2]);
    expect(threeToMath(1, 3, 2)).toEqual([1, 2, 3]);
  });
});

describe("geometry3dDrag — tay nắm", () => {
  const geometry = {
    points: [{ id: "A", x: 1, y: 2, z: 3, label: "A" }],
    elements: [
      { type: "sphere", center: [0, 0, 1], radius: 1 },
      { type: "cylinder", center: "A", radius: 1, height: 2 },
      { type: "label", text: "Chú thích", position: [1, 1, 1] },
      { type: "label", text: "Bám A", pointId: "A" },
    ],
  };

  it("liệt kê điểm, tâm khối số, nhãn và bỏ tâm dạng mã điểm", () => {
    const handles = collectDragHandles(geometry);
    expect(handles.map((handle) => handle.key)).toEqual([
      "point:0",
      "center:0",
      "label:2",
      "label:3",
    ]);
    const attached = handles.find((handle) => handle.key === "label:3");
    expect(attached).toMatchObject({
      kind: "label",
      pointIndex: 0,
      offset: [0, 0, 0.3],
    });
    expect(attached?.position[0]).toBeCloseTo(1);
    expect(attached?.position[1]).toBeCloseTo(2);
    expect(attached?.position[2]).toBeCloseTo(3.3);
  });

  it("chọn tay nắm gần con trỏ và ưu tiên tay nắm đang chọn", () => {
    const cameraCenter = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
    cameraCenter.position.set(0, 0, 10);
    cameraCenter.lookAt(0, 0, 0);
    cameraCenter.updateMatrixWorld();
    const point: DragHandle = {
      key: "point:0",
      kind: "point",
      id: "A",
      label: "A",
      position: [0, 0, 0],
      offset: [0, 0, 0],
      pointIndex: 0,
    };
    const center: DragHandle = {
      key: "center:0",
      kind: "center",
      id: "Mặt cầu 1",
      label: "Mặt cầu",
      position: [0, 0, 0],
      offset: [0, 0, 0],
      elementIndex: 0,
    };
    expect(
      pickDragHandle({ x: 0, y: 0 }, cameraCenter, [point, center], 400, 400)
        ?.key
    ).toBe("point:0");
    expect(
      pickDragHandle(
        { x: 0, y: 0 },
        cameraCenter,
        [point, center],
        400,
        400,
        { selectedKey: "center:0" }
      )?.key
    ).toBe("center:0");
    expect(
      pickDragHandle({ x: 0.95, y: 0.95 }, cameraCenter, [point], 400, 400)
    ).toBeNull();
  });
});

describe("geometry3dDrag — cập nhật geometry", () => {
  it("kéo điểm ngang (x, y), giữ z, snap 0,25 và không sửa object gốc", () => {
    const geometry = {
      points: [{ id: "A", x: 1, y: 2, z: 3, label: "A" }],
      elements: [],
    };
    const handle = collectDragHandles(geometry)[0];
    const result = applyDragToGeometry(geometry, handle, [3.13, 4.9, 9], {
      mode: "xy",
      snap: true,
    });
    expect(result.changed).toBe(true);
    const point = (result.geometry.points as Record<string, unknown>[])[0];
    expect(point).toMatchObject({ id: "A", x: 3.25, y: 5, z: 3 });
    expect((geometry.points[0] as Record<string, unknown>).x).toBe(1);
  });

  it("kéo đứng chỉ đổi z và kẹp giới hạn ±1000", () => {
    const geometry = {
      points: [{ id: "A", x: 1, y: 2, z: 3, label: "A" }],
      elements: [],
    };
    const handle = collectDragHandles(geometry)[0];
    const zResult = applyDragToGeometry(geometry, handle, [50, 60, 10.1], {
      mode: "z",
      snap: true,
    });
    expect((zResult.geometry.points as Record<string, unknown>[])[0]).toMatchObject({
      x: 1,
      y: 2,
      z: 10,
    });
    const clamped = applyDragToGeometry(geometry, handle, [5000, -5000, 0], {
      mode: "xy",
      snap: false,
    });
    expect((clamped.geometry.points as Record<string, unknown>[])[0]).toMatchObject({
      x: 1000,
      y: -1000,
      z: 3,
    });
    const noSnap = applyDragToGeometry(geometry, handle, [1.13, 2.26, 3], {
      mode: "xy",
      snap: false,
    });
    expect((noSnap.geometry.points as Record<string, unknown>[])[0]).toMatchObject({
      x: 1.13,
      y: 2.26,
    });
  });

  it("kéo tâm khối và nhãn có position, giữ nguyên điểm", () => {
    const geometry = {
      points: [{ id: "A", x: 1, y: 2, z: 3 }],
      elements: [
        { type: "sphere", center: [0, 0, 1], radius: 1 },
        { type: "label", text: "O", position: [1, 1, 1] },
      ],
    };
    const handles = collectDragHandles(geometry);
    const center = applyDragToGeometry(
      geometry,
      handles.find((item) => item.key === "center:0") as DragHandle,
      [2.1, -1.9, 99],
      { mode: "xy", snap: false }
    );
    expect((center.geometry.elements as Record<string, unknown>[])[0]).toMatchObject({
      type: "sphere",
      center: [2.1, -1.9, 1],
    });
    const label = applyDragToGeometry(
      geometry,
      handles.find((item) => item.key === "label:1") as DragHandle,
      [0, 0, 4.5],
      { mode: "z", snap: false }
    );
    expect((label.geometry.elements as Record<string, unknown>[])[1]).toMatchObject({
      position: [1, 1, 4.5],
    });
    expect((label.geometry.points as Record<string, unknown>[])[0]).toMatchObject({
      x: 1,
      y: 2,
      z: 3,
    });
  });

  it("kéo nhãn gắn pointId thì di chuyển điểm và giữ độ lệch 0,3", () => {
    const geometry = {
      points: [{ id: "A", x: 1, y: 2, z: 3, label: "A" }],
      elements: [{ type: "label", text: "A", pointId: "A" }],
    };
    const handle = collectDragHandles(geometry).find(
      (item) => item.key === "label:0"
    ) as DragHandle;
    const xy = applyDragToGeometry(geometry, handle, [4, 5, 3.3], {
      mode: "xy",
      snap: false,
    });
    expect((xy.geometry.points as Record<string, unknown>[])[0]).toMatchObject({
      x: 4,
      y: 5,
      z: 3,
    });
    const z = applyDragToGeometry(geometry, handle, [1, 2, 10.3], {
      mode: "z",
      snap: false,
    });
    expect((z.geometry.points as Record<string, unknown>[])[0]).toMatchObject({
      x: 1,
      y: 2,
      z: 10,
    });
  });
});

describe("geometry3dDrag — chiếu tia và kiểm tra dữ liệu", () => {
  it("chiếu tâm màn hình lên mặt phẳng ngang qua điểm", () => {
    const camera = makeCamera();
    const position = positionForDrag({ x: 0, y: 0 }, camera, [1, 2, 3], "xy");
    expect(position).not.toBeNull();
    expect(position?.[0]).toBeCloseTo(3.5, 4);
    expect(position?.[1]).toBeCloseTo(4.5, 4);
    expect(position?.[2]).toBe(3);
  });

  it("kéo đứng giữ nguyên x, y và đổi z", () => {
    const camera = makeCamera();
    const position = positionForDrag({ x: 0, y: 0 }, camera, [1, 2, 3], "z");
    expect(position).not.toBeNull();
    expect(position?.[0]).toBe(1);
    expect(position?.[1]).toBe(2);
    expect(Number.isFinite(position?.[2])).toBe(true);
  });

  it("kiểm tra nhanh dữ liệu hợp lệ và bắt lỗi thường gặp", () => {
    const valid = {
      points: [{ id: "A", x: 1, y: 2, z: 3 }],
      elements: [
        { type: "sphere", center: "A", radius: 1 },
        { type: "label", text: "A", pointId: "A" },
      ],
    };
    expect(validateGeometry3DLocal(valid)).toBeNull();
    expect(
      validateGeometry3DLocal({
        points: [{ id: "A", x: 2000, y: 0, z: 0 }],
        elements: [],
      })
    ).toContain("vượt quá giới hạn");
    expect(
      validateGeometry3DLocal({
        points: [{ id: "A", x: 0, y: 0, z: 0 }],
        elements: [{ type: "sphere", center: "A", radius: 0 }],
      })
    ).toContain("bán kính");
    expect(
      validateGeometry3DLocal({
        points: [
          { id: "A", x: 0, y: 0, z: 0 },
          { id: "A", x: 1, y: 0, z: 0 },
        ],
        elements: [],
      })
    ).toContain("bị trùng");
  });
});
