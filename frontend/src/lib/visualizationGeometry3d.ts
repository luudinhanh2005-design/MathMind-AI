/** Chuyển đổi qua lại giữa dữ liệu geometry3d (JSON) và form nhập liệu. */

export type GeoElementType =
  | "segment"
  | "line"
  | "ray"
  | "vector"
  | "polygon"
  | "polyhedron"
  | "sphere"
  | "cylinder"
  | "cone"
  | "box"
  | "label";

export interface GeoPointInput {
  id: string;
  label: string;
  x: string;
  y: string;
  z: string;
  color: string;
}

export interface GeoElementInput {
  /** Khoá React, chỉ dùng trong giao diện. */
  key: string;
  type: GeoElementType;
  /** Danh sách mã điểm, cách nhau bởi dấu phẩy (cho đoạn, đa giác...). */
  points: string;
  /** Mỗi dòng một mặt, các điểm cách nhau bởi dấu phẩy (cho khối đa diện). */
  faces: string;
  /** Mã điểm hoặc toạ độ dạng "x,y,z". */
  center: string;
  radius: string;
  height: string;
  /** Kích thước hình hộp dạng "x,y,z". */
  size: string;
  text: string;
  position: string;
  color: string;
}

let keyCounter = 0;
function nextKey(): string {
  keyCounter += 1;
  return `geo-el-${keyCounter}`;
}

export const POINT_COLORS = ["#f59e0b", "#38bdf8", "#f472b6", "#34d399", "#a78bfa"];
export const ELEMENT_COLORS = ["#818cf8", "#60a5fa", "#f472b6", "#34d399", "#fbbf24"];

export function emptyPointInput(index = 0): GeoPointInput {
  return {
    id: "",
    label: "",
    x: "0",
    y: "0",
    z: "0",
    color: POINT_COLORS[index % POINT_COLORS.length],
  };
}

export function emptyElementInput(type: GeoElementType = "segment"): GeoElementInput {
  const defaults: Partial<GeoElementInput> = {};
  if (type === "sphere") {
    defaults.center = "0,0,0";
    defaults.radius = "2";
  } else if (type === "cylinder" || type === "cone") {
    defaults.center = "0,0,0";
    defaults.radius = "1.5";
    defaults.height = "3";
  } else if (type === "box") {
    defaults.center = "0,0,0";
    defaults.size = "2,3,4";
  } else if (type === "label") {
    defaults.text = "O";
    defaults.position = "0,0,0";
  } else if (type === "polyhedron") {
    defaults.faces = "A,B,C,D\nS,A,B\nS,B,C\nS,C,D\nS,D,A";
  } else {
    defaults.points = "A,B";
  }
  return {
    key: nextKey(),
    type,
    points: "",
    faces: "",
    center: "",
    radius: "",
    height: "",
    size: "",
    text: "",
    position: "",
    color: ELEMENT_COLORS[0],
    ...defaults,
  };
}

export function isPointElementType(type: GeoElementType): boolean {
  return ["segment", "line", "ray", "vector", "polygon"].includes(type);
}

function textOf(value: unknown): string {
  if (value === null || value === undefined) return "";
  return String(value);
}

function numberText(value: unknown, fallback = "0"): string {
  const number = Number(value);
  return Number.isFinite(number) ? String(number) : fallback;
}

function vecText(value: unknown): string {
  if (!Array.isArray(value)) return "";
  return value.map((item) => numberText(item)).join(",");
}

/** Đổ dữ liệu geometry3d có sẵn (preset) vào form nhập liệu. */
export function geometryInputsFromSpec(geometry: Record<string, unknown> | undefined): {
  points: GeoPointInput[];
  elements: GeoElementInput[];
} {
  const rawPoints = Array.isArray(geometry?.points) ? geometry.points : [];
  const points: GeoPointInput[] = [];
  rawPoints.forEach((raw, index) => {
    if (!raw || typeof raw !== "object") return;
    const item = raw as Record<string, unknown>;
    points.push({
      id: textOf(item.id ?? index),
      label: textOf(item.label),
      x: numberText(item.x),
      y: numberText(item.y),
      z: numberText(item.z),
      color: typeof item.color === "string" ? item.color : POINT_COLORS[index % POINT_COLORS.length],
    });
  });

  const rawElements = Array.isArray(geometry?.elements) ? geometry.elements : [];
  const elements: GeoElementInput[] = [];
  rawElements.forEach((raw, index) => {
    if (!raw || typeof raw !== "object") return;
    const item = raw as Record<string, unknown>;
    const type = textOf(item.type) as GeoElementType;
    if (!type) return;
    const base = emptyElementInput(type);
    const pointIds = Array.isArray(item.pointIds)
      ? item.pointIds.map((id) => textOf(id)).join(",")
      : "";
    const faces = Array.isArray(item.faces)
      ? item.faces
          .map((face) =>
            Array.isArray(face) ? face.map((id) => textOf(id)).join(",") : ""
          )
          .join("\n")
      : "";
    const center =
      typeof item.center === "string" || typeof item.center === "number"
        ? textOf(item.center)
        : vecText(item.center);
    elements.push({
      ...base,
      type,
      points: pointIds,
      faces,
      center,
      radius: item.radius === undefined ? base.radius : numberText(item.radius),
      height: item.height === undefined ? base.height : numberText(item.height),
      size: item.size === undefined ? base.size : vecText(item.size),
      text: textOf(item.text),
      position: vecText(item.position),
      color:
        typeof item.color === "string"
          ? item.color
          : ELEMENT_COLORS[index % ELEMENT_COLORS.length],
    });
  });

  return { points, elements };
}

function splitIds(text: string): string[] {
  return text
    .split(/[,\n;]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function parseNumber(raw: string, label: string, errors: string[]): number | null {
  const text = raw.trim().replace(",", ".");
  if (!text) {
    errors.push(`${label} không được để trống.`);
    return null;
  }
  const value = Number(text);
  if (!Number.isFinite(value)) {
    errors.push(`${label} phải là số.`);
    return null;
  }
  return value;
}

function parseVec(raw: string, label: string, errors: string[]): number[] | null {
  const pieces = raw
    .split(/[,\s;]+/)
    .map((item) => item.trim())
    .filter(Boolean);
  if (pieces.length !== 3) {
    errors.push(`${label} cần đúng 3 số dạng x,y,z.`);
    return null;
  }
  const values = pieces.map((piece) => Number(piece));
  if (values.some((value) => !Number.isFinite(value))) {
    errors.push(`${label} cần đúng 3 số dạng x,y,z.`);
    return null;
  }
  return values;
}

/**
 * Dựng JSON geometry3d từ form. Trả về danh sách lỗi rõ ràng nếu thiếu dữ liệu.
 */
export function buildGeometry3DFromInputs(
  points: GeoPointInput[],
  elements: GeoElementInput[]
): { geometry: Record<string, unknown>; errors: string[] } {
  const errors: string[] = [];
  const geometryPoints: Record<string, unknown>[] = [];
  const pointIds = new Set<string>();

  points.forEach((point, index) => {
    const id = point.id.trim();
    if (!id) {
      errors.push(`Điểm thứ ${index + 1} thiếu mã điểm.`);
    } else if (pointIds.has(id)) {
      errors.push(`Mã điểm bị trùng: ${id}.`);
    } else {
      pointIds.add(id);
    }
    const x = parseNumber(point.x, `Toạ độ x của điểm ${id || index + 1}`, errors);
    const y = parseNumber(point.y, `Toạ độ y của điểm ${id || index + 1}`, errors);
    const z = parseNumber(point.z, `Toạ độ z của điểm ${id || index + 1}`, errors);
    if (x === null || y === null || z === null) return;
    geometryPoints.push({
      id: id || String(index),
      x,
      y,
      z,
      label: point.label.trim() || id,
      color: point.color || POINT_COLORS[index % POINT_COLORS.length],
    });
  });

  const geometryElements: Record<string, unknown>[] = [];
  elements.forEach((element, index) => {
    const label = `Phần tử thứ ${index + 1}`;
    const color = element.color || ELEMENT_COLORS[0];
    if (isPointElementType(element.type)) {
      const ids = splitIds(element.points);
      if (element.type === "polygon" && ids.length < 3) {
        errors.push(`${label} (đa giác) cần ít nhất 3 điểm.`);
        return;
      }
      if (element.type !== "polygon" && ids.length !== 2) {
        errors.push(`${label} cần đúng 2 điểm.`);
        return;
      }
      geometryElements.push({ type: element.type, pointIds: ids, color });
      return;
    }
    if (element.type === "polyhedron") {
      const faces = element.faces
        .split(/\n|;/)
        .map((line) => splitIds(line))
        .filter((face) => face.length > 0);
      if (!faces.length || faces.some((face) => face.length < 3)) {
        errors.push(`${label} (khối đa diện) cần mỗi mặt ít nhất 3 điểm.`);
        return;
      }
      geometryElements.push({ type: "polyhedron", faces, color });
      return;
    }
    if (element.type === "label") {
      const text = element.text.trim();
      if (!text) {
        errors.push(`${label} (nhãn) thiếu nội dung.`);
        return;
      }
      const position = parseVec(element.position, `Vị trí ${label}`, errors);
      if (!position) return;
      geometryElements.push({ type: "label", text, position, color });
      return;
    }

    // Các khối có tâm: điểm có sẵn hoặc toạ độ x,y,z.
    const centerRef = element.center.trim();
    if (!centerRef) {
      errors.push(`${label} thiếu tâm (mã điểm hoặc x,y,z).`);
      return;
    }
    let center: string | number[] = centerRef;
    if (!pointIds.has(centerRef)) {
      const position = parseVec(centerRef, `Tâm ${label}`, errors);
      if (!position) return;
      center = position;
    }

    if (element.type === "box") {
      const size = parseVec(element.size, `Kích thước ${label}`, errors);
      if (!size || size.some((value) => value <= 0)) {
        if (size) errors.push(`Kích thước ${label} phải lớn hơn 0.`);
        return;
      }
      geometryElements.push({ type: "box", center, size, color });
      return;
    }

    const radius = parseNumber(element.radius, `Bán kính ${label}`, errors);
    if (radius === null || radius <= 0) {
      if (radius !== null) errors.push(`Bán kính ${label} phải lớn hơn 0.`);
      return;
    }
    if (element.type === "sphere") {
      geometryElements.push({ type: "sphere", center, radius, color });
      return;
    }
    const height = parseNumber(element.height, `Chiều cao ${label}`, errors);
    if (height === null || height <= 0) {
      if (height !== null) errors.push(`Chiều cao ${label} phải lớn hơn 0.`);
      return;
    }
    geometryElements.push({ type: element.type, center, radius, height, color });
  });

  if (geometryPoints.length === 0 && geometryElements.length === 0) {
    errors.push("Cần ít nhất một điểm hoặc một phần tử cho hình khối 3D.");
  }
  return { geometry: { points: geometryPoints, elements: geometryElements }, errors };
}
