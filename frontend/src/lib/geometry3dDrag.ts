/**
 * Toán kéo thả hình khối 3D (geometry3d): chuyển toạ độ toán ↔ three.js,
 * tìm tay nắm gần con trỏ, chiếu tia lên mặt phẳng kéo, snap lưới, kẹp giới hạn
 * và cập nhật geometry bất biến. Không phụ thuộc React/WebGL để test được.
 */

import * as THREE from "three";

export type Vec3Math = [number, number, number];
export type DragMode = "xy" | "z";
export type DragHandleKind = "point" | "center" | "label";

export interface DragHandle {
  /** Khoá duy nhất trong một geometry. */
  key: string;
  kind: DragHandleKind;
  /** Mã điểm / mã phần tử để hiện trên thanh trạng thái. */
  id: string;
  /** Tên thân thiện để hiện trên thanh trạng thái. */
  label: string;
  /** Vị trí tay nắm theo toạ độ toán (x, y, z). */
  position: Vec3Math;
  /** Độ lệch giữa tay nắm và toạ độ thật của điểm (nhãn gắn pointId). */
  offset: Vec3Math;
  /** Chỉ số điểm trong geometry.points (kéo điểm hoặc nhãn gắn điểm). */
  pointIndex?: number;
  /** Chỉ số phần tử trong geometry.elements (tâm khối hoặc nhãn có position). */
  elementIndex?: number;
}

export interface DragOptions {
  mode: DragMode;
  snap: boolean;
  snapStep?: number;
}

export const DRAG_COORD_LIMIT = 1000;
export const DEFAULT_SNAP_STEP = 0.25;
export const MAX_GEOMETRY3D_POINTS = 200;
export const MAX_GEOMETRY3D_ELEMENTS = 100;

type RawRecord = Record<string, unknown>;

const SOLID_LABELS: Record<string, string> = {
  sphere: "Mặt cầu",
  cylinder: "Hình trụ",
  cone: "Hình nón",
  box: "Hình hộp",
};

const SUPPORTED_TYPES = new Set([
  "segment",
  "line",
  "ray",
  "vector",
  "polygon",
  "polyhedron",
  "sphere",
  "cylinder",
  "cone",
  "box",
  "label",
]);

function finite(value: unknown): number | null {
  if (typeof value === "boolean" || value === null || value === undefined) return null;
  if (typeof value === "string" && value.trim() === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function readVec3(value: unknown): Vec3Math | null {
  if (!Array.isArray(value) || value.length !== 3) return null;
  const x = finite(value[0]);
  const y = finite(value[1]);
  const z = finite(value[2]);
  if (x === null || y === null || z === null) return null;
  return [x, y, z];
}

/** Đổi toạ độ toán (x, y, z) sang three.js (trục Y hướng lên). */
export function mathToThree(x: number, y: number, z: number): [number, number, number] {
  return [x, z, y];
}

/** Đổi toạ độ three.js (X, Y, Z) về toạ độ toán (x, y, z). */
export function threeToMath(x: number, y: number, z: number): Vec3Math {
  return [x, z, y];
}

export function snapValue(value: number, enabled: boolean, step = DEFAULT_SNAP_STEP): number {
  if (!enabled || !Number.isFinite(step) || step <= 0) return value;
  const snapped = Math.round(value / step) * step;
  const rounded = Number(snapped.toFixed(6));
  return Object.is(rounded, -0) ? 0 : rounded;
}

export function clampCoordinate(value: number): number {
  return Math.min(DRAG_COORD_LIMIT, Math.max(-DRAG_COORD_LIMIT, value));
}

function cleanCoordinate(value: number, options: DragOptions): number {
  const step = options.snapStep ?? DEFAULT_SNAP_STEP;
  return clampCoordinate(snapValue(value, options.snap, step));
}

function isRecord(value: unknown): value is RawRecord {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function rawPoints(geometry: RawRecord | undefined): unknown[] {
  return Array.isArray(geometry?.points) ? (geometry.points as unknown[]) : [];
}

function rawElements(geometry: RawRecord | undefined): unknown[] {
  return Array.isArray(geometry?.elements) ? (geometry.elements as unknown[]) : [];
}

/**
 * Liệt kê các tay nắm kéo được: điểm, tâm khối có toạ độ số, nhãn có position
 * hoặc gắn pointId. Tâm khối dạng mã điểm không tạo tay nắm riêng vì kéo chính
 * điểm đó. Thứ tự: điểm → tâm khối → nhãn (ưu tiên khi trùng vị trí).
 */
export function collectDragHandles(geometry: RawRecord | undefined): DragHandle[] {
  const handles: DragHandle[] = [];
  const points = rawPoints(geometry);
  const elements = rawElements(geometry);

  const pointIndexById = new Map<string, number>();
  const pointPositions = new Map<number, Vec3Math>();

  points.forEach((raw, index) => {
    if (!isRecord(raw)) return;
    const x = finite(raw.x);
    const y = finite(raw.y);
    const z = finite(raw.z);
    if (x === null || y === null || z === null) return;
    const id = String(raw.id ?? index);
    pointIndexById.set(id, index);
    pointIndexById.set(String(index), index);
    pointPositions.set(index, [x, y, z]);
    handles.push({
      key: `point:${index}`,
      kind: "point",
      id,
      label: String(raw.label ?? raw.id ?? id) || id,
      position: [x, y, z],
      offset: [0, 0, 0],
      pointIndex: index,
    });
  });

  elements.forEach((raw, index) => {
    if (!isRecord(raw)) return;
    const type = String(raw.type || "");

    if (type in SOLID_LABELS) {
      const center = readVec3(raw.center);
      if (center) {
        handles.push({
          key: `center:${index}`,
          kind: "center",
          id: `${SOLID_LABELS[type]} ${index + 1}`,
          label: SOLID_LABELS[type],
          position: center,
          offset: [0, 0, 0],
          elementIndex: index,
        });
      }
      return;
    }

    if (type !== "label") return;
    const text = String(raw.text ?? "").trim();
    const labelName = text || `Nhãn ${index + 1}`;
    const numericPosition = readVec3(raw.position);
    if (numericPosition) {
      handles.push({
        key: `label:${index}`,
        kind: "label",
        id: labelName,
        label: labelName,
        position: numericPosition,
        offset: [0, 0, 0],
        elementIndex: index,
      });
      return;
    }
    // Nhãn không có position thì bám theo pointId (cùng độ lệch +0,3 theo trục z như renderer).
    if (raw.pointId !== undefined && raw.pointId !== null && typeof raw.pointId !== "boolean") {
      const pointIndex = pointIndexById.get(String(raw.pointId));
      if (pointIndex === undefined) return;
      const point = pointPositions.get(pointIndex);
      if (!point) return;
      handles.push({
        key: `label:${index}`,
        kind: "label",
        id: String(raw.pointId),
        label: labelName,
        position: [point[0], point[1], point[2] + 0.3],
        offset: [0, 0, 0.3],
        pointIndex,
      });
    }
  });

  return handles;
}

/**
 * Cập nhật geometry bất biến khi kéo một tay nắm tới `nextPosition`.
 * - mode "xy": chỉ đổi x, y; giữ nguyên z.
 * - mode "z": chỉ đổi z; giữ nguyên x, y.
 * - snap + kẹp toạ độ trong [-1000, 1000].
 */
export function applyDragToGeometry(
  geometry: RawRecord | undefined,
  handle: DragHandle,
  nextPosition: Vec3Math,
  options: DragOptions
): { geometry: RawRecord; changed: boolean } {
  const baseGeometry: RawRecord = isRecord(geometry) ? geometry : {};
  if (!nextPosition.every((value) => Number.isFinite(value))) {
    return { geometry: baseGeometry, changed: false };
  }
  const points = rawPoints(baseGeometry);
  const elements = rawElements(baseGeometry);

  let base: Vec3Math | null = null;
  if (handle.pointIndex !== undefined) {
    const point = points[handle.pointIndex];
    if (isRecord(point)) {
      const x = finite(point.x);
      const y = finite(point.y);
      const z = finite(point.z);
      if (x !== null && y !== null && z !== null) base = [x, y, z];
    }
  } else if (handle.elementIndex !== undefined) {
    const element = elements[handle.elementIndex];
    if (isRecord(element)) {
      base =
        handle.kind === "center"
          ? readVec3(element.center)
          : readVec3(element.position);
    }
  }
  if (!base) return { geometry: baseGeometry, changed: false };

  const offset = handle.offset;
  const target: Vec3Math = [
    nextPosition[0] - offset[0],
    nextPosition[1] - offset[1],
    nextPosition[2] - offset[2],
  ];
  const next: Vec3Math = [...base];
  if (options.mode === "xy") {
    next[0] = cleanCoordinate(target[0], options);
    next[1] = cleanCoordinate(target[1], options);
  } else {
    next[2] = cleanCoordinate(target[2], options);
  }

  const changed =
    Math.abs(next[0] - base[0]) > 1e-9 ||
    Math.abs(next[1] - base[1]) > 1e-9 ||
    Math.abs(next[2] - base[2]) > 1e-9;
  if (!changed) return { geometry: baseGeometry, changed: false };

  if (handle.pointIndex !== undefined) {
    const pointIndex = handle.pointIndex;
    const nextPoints = points.map((raw, index) => {
      if (index !== pointIndex || !isRecord(raw)) return raw;
      return { ...raw, x: next[0], y: next[1], z: next[2] };
    });
    return { geometry: { ...baseGeometry, points: nextPoints }, changed: true };
  }

  const elementIndex = handle.elementIndex as number;
  const nextElements = elements.map((raw, index) => {
    if (index !== elementIndex || !isRecord(raw)) return raw;
    return handle.kind === "center"
      ? { ...raw, center: [next[0], next[1], next[2]] }
      : { ...raw, position: [next[0], next[1], next[2]] };
  });
  return { geometry: { ...baseGeometry, elements: nextElements }, changed: true };
}

/**
 * Chọn tay nắm gần con trỏ nhất trên màn hình (đơn vị pixel). Không cần raycast
 * lưới: mỗi tay nắm chiếu về một điểm 2D, vùng bắt lớn hơn cho cảm ứng.
 */
export function pickDragHandle(
  ndc: { x: number; y: number },
  camera: THREE.Camera,
  handles: DragHandle[],
  width: number,
  height: number,
  options: { thresholdPx?: number; selectedKey?: string | null } = {}
): DragHandle | null {
  if (width <= 0 || height <= 0 || handles.length === 0) return null;
  camera.updateMatrixWorld();
  const threshold = options.thresholdPx ?? 20;
  const pointerX = (ndc.x * 0.5 + 0.5) * width;
  const pointerY = (1 - (ndc.y * 0.5 + 0.5)) * height;

  let best: DragHandle | null = null;
  let bestScore = Number.POSITIVE_INFINITY;
  let bestPriority = Number.POSITIVE_INFINITY;

  for (const handle of handles) {
    const world = mathToThree(handle.position[0], handle.position[1], handle.position[2]);
    const projected = new THREE.Vector3(world[0], world[1], world[2]).project(camera);
    if (!Number.isFinite(projected.x) || !Number.isFinite(projected.y)) continue;
    const screenX = (projected.x * 0.5 + 0.5) * width;
    const screenY = (1 - (projected.y * 0.5 + 0.5)) * height;
    let score = Math.hypot(screenX - pointerX, screenY - pointerY);
    if (options.selectedKey === handle.key) score -= 6;
    if (score > threshold) continue;
    const priority = handle.kind === "point" ? 0 : handle.kind === "label" ? 1 : 2;
    if (
      score < bestScore - 0.5 ||
      (Math.abs(score - bestScore) <= 0.5 && priority < bestPriority)
    ) {
      best = handle;
      bestScore = score;
      bestPriority = priority;
    }
  }
  return best;
}

/**
 * Chiếu tia từ con trỏ lên mặt phẳng kéo:
 * - "xy": mặt phẳng ngang qua điểm bắt đầu (giữ z).
 * - "z": mặt phẳng thẳng đứng quay về phía camera (giữ x, y, chỉ lấy z).
 */
export function positionForDrag(
  ndc: { x: number; y: number },
  camera: THREE.Camera,
  start: Vec3Math,
  mode: DragMode
): Vec3Math | null {
  camera.updateMatrixWorld();
  const raycaster = new THREE.Raycaster();
  raycaster.setFromCamera(new THREE.Vector2(ndc.x, ndc.y), camera);
  const startThree = mathToThree(start[0], start[1], start[2]);
  const anchor = new THREE.Vector3(startThree[0], startThree[1], startThree[2]);
  const hit = new THREE.Vector3();

  if (mode === "xy") {
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -anchor.y);
    if (!raycaster.ray.intersectPlane(plane, hit)) return null;
    const math = threeToMath(hit.x, hit.y, hit.z);
    return [math[0], math[1], start[2]];
  }

  const horizontal = new THREE.Vector3(
    camera.position.x - anchor.x,
    0,
    camera.position.z - anchor.z
  );
  if (horizontal.lengthSq() < 1e-6) horizontal.set(0, 0, 1);
  horizontal.normalize();
  const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(horizontal, anchor);
  if (!raycaster.ray.intersectPlane(plane, hit)) return null;
  const math = threeToMath(hit.x, hit.y, hit.z);
  return [start[0], start[1], math[2]];
}

/**
 * Kiểm tra nhanh phía client trước khi gửi backend. Trả về câu lỗi đầu tiên
 * hoặc null nếu hợp lệ. Backend vẫn là nơi kiểm chứng cuối cùng.
 */
export function validateGeometry3DLocal(geometry: RawRecord | undefined): string | null {
  if (!isRecord(geometry)) return "Hình khối 3D thiếu dữ liệu geometry.";
  const points = rawPoints(geometry);
  const elements = rawElements(geometry);
  if (!Array.isArray(geometry.points)) return "Danh sách điểm của hình khối 3D không hợp lệ.";
  if (!Array.isArray(geometry.elements)) return "Danh sách phần tử của hình khối 3D không hợp lệ.";
  if (points.length === 0 && elements.length === 0) {
    return "Hình khối 3D cần ít nhất một điểm hoặc một phần tử.";
  }
  if (points.length > MAX_GEOMETRY3D_POINTS) {
    return `Hình khối 3D tối đa ${MAX_GEOMETRY3D_POINTS} điểm.`;
  }
  if (elements.length > MAX_GEOMETRY3D_ELEMENTS) {
    return `Hình khối 3D tối đa ${MAX_GEOMETRY3D_ELEMENTS} phần tử.`;
  }

  const pointIds = new Set<string>();
  for (let index = 0; index < points.length; index += 1) {
    const raw = points[index];
    if (!isRecord(raw)) return `Điểm thứ ${index + 1} của hình khối 3D không hợp lệ.`;
    for (const axis of ["x", "y", "z"] as const) {
      const value = finite(raw[axis]);
      if (value === null) {
        return `Điểm thứ ${index + 1} thiếu toạ độ ${axis} hợp lệ.`;
      }
      if (Math.abs(value) > DRAG_COORD_LIMIT) {
        return `Toạ độ điểm thứ ${index + 1} vượt quá giới hạn cho phép.`;
      }
    }
    const id = raw.id ? String(raw.id) : String(index);
    if (pointIds.has(id)) return `Mã điểm bị trùng trong hình khối 3D: ${id}.`;
    pointIds.add(id);
    if (!raw.id) pointIds.add(String(index));
  }

  for (let index = 0; index < elements.length; index += 1) {
    const raw = elements[index];
    const label = `Phần tử thứ ${index + 1}`;
    if (!isRecord(raw)) return `${label} của hình khối 3D không hợp lệ.`;
    const type = String(raw.type || "");
    if (!SUPPORTED_TYPES.has(type)) return `${label}: loại hình 3D không hỗ trợ (${type || "trống"}).`;
    const hasPointRef = (ref: unknown): boolean => {
      if (ref === null || ref === undefined || typeof ref === "boolean") return false;
      if (typeof ref === "string" || typeof ref === "number") return pointIds.has(String(ref));
      return false;
    };
    const centerValid = (element: RawRecord): boolean => {
      if (typeof element.center === "string" || typeof element.center === "number") {
        return hasPointRef(element.center);
      }
      return readVec3(element.center) !== null;
    };

    if (type === "sphere" || type === "cylinder" || type === "cone") {
      if (!centerValid(raw)) return `${label}: thiếu tâm hợp lệ cho ${type}.`;
      const radius = finite(raw.radius);
      if (radius === null || radius <= 0 || radius > 100) {
        return `${label}: bán kính phải nằm trong khoảng (0; 100].`;
      }
      if (type !== "sphere") {
        const height = finite(raw.height);
        if (height === null || height <= 0 || height > 100) {
          return `${label}: chiều cao phải nằm trong khoảng (0; 100].`;
        }
      }
    } else if (type === "box") {
      if (!centerValid(raw)) return `${label}: thiếu tâm hợp lệ cho hình hộp.`;
      const size = readVec3(raw.size);
      if (!size || size.some((value) => value <= 0 || value > 100)) {
        return `${label}: kích thước hình hộp không hợp lệ.`;
      }
    } else if (type === "label") {
      const text = typeof raw.text === "string" ? raw.text.trim() : "";
      if (!text || text.length > 80) return `${label}: nhãn phải có nội dung (tối đa 80 ký tự).`;
      if (!readVec3(raw.position) && !hasPointRef(raw.pointId)) {
        return `${label}: nhãn cần position hoặc pointId hợp lệ.`;
      }
    }
  }
  return null;
}
