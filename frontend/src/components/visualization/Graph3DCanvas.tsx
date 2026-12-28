import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Redo2, RotateCcw, Undo2 } from "lucide-react";
import {
  applyDragToGeometry,
  collectDragHandles,
  mathToThree,
  pickDragHandle,
  positionForDrag,
  type DragHandle,
  type DragMode,
  type Vec3Math,
} from "../../lib/geometry3dDrag";
import type {
  VizExpression,
  VizMarker,
  VizSegments,
  VisualizationSpec,
} from "../../types/visualization";

export interface Graph3DCanvasProps {
  spec: VisualizationSpec;
  samples: Record<string, VizSegments>;
  markers: VizMarker[];
  height?: number;
  /** Bật kéo điểm/tâm khối/nhãn trực tiếp trên hình (chỉ cho geometry3d). */
  editable?: boolean;
  onGeometryCommit?: (geometry: Record<string, unknown>) => void;
  canUndo?: boolean;
  canRedo?: boolean;
  onUndo?: () => void;
  onRedo?: () => void;
  onReset?: () => void;
}

function webglAvailable(): boolean {
  if (typeof document === "undefined") return false;
  try {
    const canvas = document.createElement("canvas");
    return Boolean(
      canvas.getContext("webgl2") ||
        canvas.getContext("webgl") ||
        canvas.getContext("experimental-webgl")
    );
  } catch {
    return false;
  }
}

type Vec3 = [number, number, number];

/** Đổi toạ độ toán (x, y, z) sang toạ độ three.js (trục Y hướng lên). */
function toThree(x: number, y: number, z: number): Vec3 {
  return mathToThree(x, y, z);
}

function toVec3(point: unknown): Vec3 | null {
  if (!Array.isArray(point) || point.length < 3) return null;
  const x = Number(point[0]);
  const y = Number(point[1]);
  const z = Number(point[2]);
  if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) return null;
  return toThree(x, y, z);
}

function pointsToLineGeometry(points: Vec3[], closed = false): THREE.BufferGeometry {
  const list = closed && points.length > 0 ? [...points, points[0]] : points;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(list.flat(), 3)
  );
  return geometry;
}

function LineObject({
  points,
  color,
  closed = false,
}: {
  points: Vec3[];
  color: string;
  closed?: boolean;
}) {
  const line = useMemo(() => {
    const geometry = pointsToLineGeometry(points, closed);
    const material = new THREE.LineBasicMaterial({ color });
    const object = new THREE.Line(geometry, material);
    return { object, geometry, material };
  }, [points, color, closed]);

  useEffect(
    () => () => {
      line.geometry.dispose();
      line.material.dispose();
    },
    [line]
  );

  return <primitive object={line.object} />;
}

function ArrowHead({
  tip,
  direction,
  color,
}: {
  tip: Vec3;
  direction: Vec3;
  color: string;
}) {
  const quaternion = useMemo(() => {
    const dir = new THREE.Vector3(...direction);
    if (dir.lengthSq() < 1e-12) return new THREE.Quaternion();
    dir.normalize();
    return new THREE.Quaternion().setFromUnitVectors(
      new THREE.Vector3(0, 1, 0),
      dir
    );
  }, [direction]);

  return (
    <group position={tip} quaternion={quaternion}>
      <coneGeometry args={[0.09, 0.28, 12]} />
      <meshStandardMaterial color={color} />
    </group>
  );
}

function SurfaceMesh({
  rows,
  color,
}: {
  rows: VizSegments;
  color: string;
}) {
  const geometry = useMemo(() => {
    const positions: number[] = [];
    const indices: number[] = [];
    const cols = rows[0]?.length ?? 0;
    rows.forEach((row) => {
      row.forEach((point) => {
        const coords = point as unknown as number[];
        const x = Number(coords[0]);
        const y = Number(coords[1]);
        const z = Number(coords[2] ?? 0);
        const [tx, ty, tz] = toThree(
          Number.isFinite(x) ? x : 0,
          Number.isFinite(y) ? y : 0,
          Number.isFinite(z) ? z : 0
        );
        positions.push(tx, ty, tz);
      });
    });
    for (let r = 0; r < rows.length - 1; r += 1) {
      for (let c = 0; c < cols - 1; c += 1) {
        const a = r * cols + c;
        const b = a + 1;
        const d = (r + 1) * cols + c;
        const e = d + 1;
        indices.push(a, d, b, b, d, e);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.setIndex(indices);
    geo.computeVertexNormals();
    return geo;
  }, [rows]);

  useEffect(() => () => geometry.dispose(), [geometry]);

  if (!rows.length || !rows[0]?.length) return null;

  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        color={color || "#4f46e5"}
        roughness={0.45}
        metalness={0.05}
        side={THREE.DoubleSide}
        wireframe={false}
        transparent
        opacity={0.9}
      />
    </mesh>
  );
}

/** Đường cong 3D (x(t), y(t), z(t)) — samples là danh sách các đoạn. */
function Curve3D({ segments, color }: { segments: VizSegments; color: string }) {
  const lines = useMemo(() => {
    const result: Vec3[][] = [];
    for (const segment of segments) {
      const pts = (segment as unknown as number[][])
        .map((point) => toVec3(point))
        .filter((point): point is Vec3 => point !== null);
      if (pts.length > 1) result.push(pts);
    }
    return result;
  }, [segments]);

  if (!lines.length) return null;
  return (
    <>
      {lines.map((points, index) => (
        <LineObject key={index} points={points} color={color || "#38bdf8"} />
      ))}
    </>
  );
}

/** Mặt ẩn: samples là danh sách tam giác. */
function ImplicitMesh({ triangles, color }: { triangles: VizSegments; color: string }) {
  const geometry = useMemo(() => {
    const positions: number[] = [];
    for (const triangle of triangles) {
      const pts = (triangle as unknown as number[][])
        .map((point) => toVec3(point))
        .filter((point): point is Vec3 => point !== null);
      if (pts.length !== 3) continue;
      for (const point of pts) positions.push(...point);
    }
    if (!positions.length) return null;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.computeVertexNormals();
    return geo;
  }, [triangles]);

  useEffect(() => () => geometry?.dispose(), [geometry]);

  if (!geometry) return null;
  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        color={color || "#22d3ee"}
        roughness={0.5}
        metalness={0.05}
        flatShading
        side={THREE.DoubleSide}
        transparent
        opacity={0.88}
      />
    </mesh>
  );
}

function makeLabelSprite(text: string, color: string): THREE.Sprite | null {
  if (typeof document === "undefined") return null;
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.font = "bold 68px system-ui, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineWidth = 10;
  ctx.strokeStyle = "rgba(15, 23, 42, 0.85)";
  ctx.strokeText(text, canvas.width / 2, canvas.height / 2);
  ctx.fillStyle = color;
  ctx.fillText(text, canvas.width / 2, canvas.height / 2);
  const texture = new THREE.CanvasTexture(canvas);
  texture.needsUpdate = true;
  const material = new THREE.SpriteMaterial({
    map: texture,
    transparent: true,
    depthTest: false,
  });
  const sprite = new THREE.Sprite(material);
  sprite.scale.set(0.9, 0.45, 1);
  return sprite;
}

function LabelSprite({
  position,
  text,
  color,
}: {
  position: Vec3;
  text: string;
  color: string;
}) {
  const sprite = useMemo(() => makeLabelSprite(text, color), [text, color]);
  useEffect(
    () => () => {
      if (!sprite) return;
      const material = sprite.material as THREE.SpriteMaterial;
      material.map?.dispose();
      material.dispose();
    },
    [sprite]
  );
  if (!sprite) return null;
  return <primitive object={sprite} position={position} />;
}

// ---------------------------------------------------------------------------
// Hình khối 3D (geometry3d): điểm, đoạn/vector, đa giác, đa diện, khối tròn.
// ---------------------------------------------------------------------------

interface ParsedPoint {
  id: string;
  x: number;
  y: number;
  z: number;
  label: string;
  color: string;
}

function finiteNumber(value: unknown): number | null {
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

function parseGeometry3D(geometry: Record<string, unknown> | undefined) {
  const rawPoints = Array.isArray(geometry?.points) ? geometry?.points : [];
  const points: ParsedPoint[] = [];
  const pointMap = new Map<string, ParsedPoint>();
  rawPoints.forEach((raw, index) => {
    if (!raw || typeof raw !== "object") return;
    const item = raw as Record<string, unknown>;
    const x = finiteNumber(item.x);
    const y = finiteNumber(item.y);
    const z = finiteNumber(item.z);
    if (x === null || y === null || z === null) return;
    const id = String(item.id ?? index);
    const parsed: ParsedPoint = {
      id,
      x,
      y,
      z,
      label: String(item.label ?? item.id ?? ""),
      color: typeof item.color === "string" ? item.color : "#f59e0b",
    };
    points.push(parsed);
    pointMap.set(id, parsed);
    pointMap.set(String(index), parsed);
  });

  const resolve = (ref: unknown): ParsedPoint | null => {
    if (ref === null || ref === undefined || typeof ref === "boolean") return null;
    return pointMap.get(String(ref)) ?? null;
  };

  const resolveCenter = (el: Record<string, unknown>): Vec3 | null => {
    const center = el.center;
    if (typeof center === "string" || typeof center === "number") {
      const point = resolve(center);
      return point ? toThree(point.x, point.y, point.z) : null;
    }
    if (Array.isArray(center) && center.length === 3) {
      const x = finiteNumber(center[0]);
      const y = finiteNumber(center[1]);
      const z = finiteNumber(center[2]);
      if (x !== null && y !== null && z !== null) return toThree(x, y, z);
    }
    return null;
  };

  const elements = (
    Array.isArray(geometry?.elements) ? geometry?.elements : []
  ).filter(
    (item): item is Record<string, unknown> =>
      Boolean(item) && typeof item === "object"
  );

  return { points, elements, resolve, resolveCenter };
}

function FaceMesh({
  faces,
  color,
  opacity = 0.32,
}: {
  faces: Vec3[][];
  color: string;
  opacity?: number;
}) {
  const geometry = useMemo(() => {
    const positions: number[] = [];
    for (const face of faces) {
      for (let index = 1; index < face.length - 1; index += 1) {
        positions.push(...face[0], ...face[index], ...face[index + 1]);
      }
    }
    if (!positions.length) return null;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.computeVertexNormals();
    return geo;
  }, [faces]);

  useEffect(() => () => geometry?.dispose(), [geometry]);
  if (!geometry) return null;
  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        color={color}
        roughness={0.55}
        metalness={0.05}
        side={THREE.DoubleSide}
        transparent
        opacity={opacity}
        flatShading
      />
    </mesh>
  );
}

function SolidElement({
  element,
  resolve,
  resolveCenter,
}: {
  element: Record<string, unknown>;
  resolve: (ref: unknown) => ParsedPoint | null;
  resolveCenter: (el: Record<string, unknown>) => Vec3 | null;
}) {
  const type = String(element.type || "");
  const color = typeof element.color === "string" ? element.color : "#818cf8";
  const pointIds = Array.isArray(element.pointIds) ? element.pointIds : [];
  const coords = pointIds
    .map((id) => resolve(id))
    .filter((point): point is ParsedPoint => point !== null);

  if (type === "segment" || type === "line" || type === "ray" || type === "vector") {
    if (coords.length < 2) return null;
    const a = toThree(coords[0].x, coords[0].y, coords[0].z);
    const b = toThree(coords[1].x, coords[1].y, coords[1].z);
    const dir: Vec3 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    let start: Vec3 = a;
    let end: Vec3 = b;
    if (type === "line") {
      start = [a[0] - dir[0] * 10, a[1] - dir[1] * 10, a[2] - dir[2] * 10];
      end = [b[0] + dir[0] * 10, b[1] + dir[1] * 10, b[2] + dir[2] * 10];
    } else if (type === "ray") {
      end = [b[0] + dir[0] * 10, b[1] + dir[1] * 10, b[2] + dir[2] * 10];
    }
    return (
      <group>
        <LineObject points={[start, end]} color={color} />
        {type === "vector" ? <ArrowHead tip={b} direction={dir} color={color} /> : null}
      </group>
    );
  }

  if (type === "polygon") {
    if (coords.length < 3) return null;
    const face = coords.map((point) => toThree(point.x, point.y, point.z));
    return (
      <group>
        <FaceMesh faces={[face]} color={color} />
        <LineObject points={face} color={color} closed />
      </group>
    );
  }

  if (type === "polyhedron") {
    const rawFaces = Array.isArray(element.faces) ? element.faces : [];
    const faces: Vec3[][] = [];
    for (const rawFace of rawFaces) {
      if (!Array.isArray(rawFace)) continue;
      const face = rawFace
        .map((id) => resolve(id))
        .filter((point): point is ParsedPoint => point !== null)
        .map((point) => toThree(point.x, point.y, point.z));
      if (face.length >= 3) faces.push(face);
    }
    if (!faces.length) return null;
    return (
      <group>
        <FaceMesh faces={faces} color={color} />
        {faces.map((face, index) => (
          <LineObject key={index} points={face} color={color} closed />
        ))}
      </group>
    );
  }

  if (type === "sphere") {
    const center = resolveCenter(element);
    const radius = finiteNumber(element.radius);
    if (!center || radius === null || radius <= 0) return null;
    return (
      <mesh position={center}>
        <sphereGeometry args={[radius, 40, 28]} />
        <meshStandardMaterial
          color={color}
          roughness={0.45}
          metalness={0.08}
          transparent
          opacity={0.78}
        />
      </mesh>
    );
  }

  if (type === "cylinder" || type === "cone") {
    const center = resolveCenter(element);
    const radius = finiteNumber(element.radius);
    const height = finiteNumber(element.height);
    if (!center || radius === null || height === null || radius <= 0 || height <= 0) {
      return null;
    }
    // Trong three.js, trục Y là trục z của toán; center là tâm đáy.
    return (
      <mesh position={[center[0], center[1] + height / 2, center[2]]}>
        <cylinderGeometry
          args={[
            type === "cone" ? 0 : radius,
            radius,
            height,
            40,
            1,
            false,
          ]}
        />
        <meshStandardMaterial
          color={color}
          roughness={0.5}
          metalness={0.08}
          transparent
          opacity={0.8}
        />
      </mesh>
    );
  }

  if (type === "box") {
    const center = resolveCenter(element);
    const size = Array.isArray(element.size) ? element.size : [];
    const sx = finiteNumber(size[0]);
    const sy = finiteNumber(size[1]);
    const sz = finiteNumber(size[2]);
    if (!center || sx === null || sy === null || sz === null) return null;
    // Đổi (sx, sy, sz) toán sang three: rộng x, cao z, sâu y.
    return (
      <mesh position={center}>
        <boxGeometry args={[sx, sz, sy]} />
        <meshStandardMaterial
          color={color}
          roughness={0.5}
          metalness={0.08}
          transparent
          opacity={0.72}
        />
      </mesh>
    );
  }

  if (type === "label") {
    const text = String(element.text ?? "");
    if (!text) return null;
    let position: Vec3 | null = null;
    if (Array.isArray(element.position) && element.position.length === 3) {
      const x = finiteNumber(element.position[0]);
      const y = finiteNumber(element.position[1]);
      const z = finiteNumber(element.position[2]);
      if (x !== null && y !== null && z !== null) position = toThree(x, y, z);
    }
    if (!position) {
      const point = resolve(element.pointId);
      if (point) position = toThree(point.x, point.y + 0.3, point.z);
    }
    if (!position) return null;
    return <LabelSprite position={position} text={text} color={color} />;
  }

  return null;
}

function SolidScene({ geometry }: { geometry?: Record<string, unknown> }) {
  const parsed = useMemo(() => parseGeometry3D(geometry), [geometry]);
  return (
    <>
      {parsed.elements.map((element, index) => (
        <SolidElement
          key={index}
          element={element}
          resolve={parsed.resolve}
          resolveCenter={parsed.resolveCenter}
        />
      ))}
      {parsed.points.map((point, index) => {
        const position = toThree(point.x, point.y, point.z);
        return (
          <group key={`${point.id}-${index}`}>
            <mesh position={position}>
              <sphereGeometry args={[0.08, 16, 16]} />
              <meshStandardMaterial color={point.color} />
            </mesh>
            {point.label ? (
              <LabelSprite
                position={[position[0], position[1] + 0.3, position[2]]}
                text={point.label}
                color="#f8fafc"
              />
            ) : null}
          </group>
        );
      })}
    </>
  );
}

interface ActiveDrive {
  pointerId: number;
  handle: DragHandle;
  baseGeometry: Record<string, unknown>;
  workingGeometry: Record<string, unknown>;
  start: Vec3Math;
}

interface SceneInteractionProps {
  geometry: Record<string, unknown>;
  editable: boolean;
  dragMode: DragMode;
  snap: boolean;
  selectedKey: string | null;
  onPreview: (geometry: Record<string, unknown>) => void;
  onCommit: (geometry: Record<string, unknown>) => void;
  onSelect: (key: string) => void;
}

/**
 * Xoay/zoom bằng OrbitControls và kéo tay nắm điểm/tâm khối/nhãn bằng tia chiếu
 * lên mặt phẳng. Khi bắt trúng tay nắm thì tạm tắt OrbitControls để camera không
 * xoay theo; chỉ gọi onCommit khi thả tay (mỗi lần kéo = 1 bước hoàn tác).
 */
function SceneInteraction({
  geometry,
  editable,
  dragMode,
  snap,
  selectedKey,
  onPreview,
  onCommit,
  onSelect,
}: SceneInteractionProps) {
  const { camera, gl } = useThree();
  const controlsRef = useRef<OrbitControls | null>(null);
  const activeRef = useRef<ActiveDrive | null>(null);
  const frameRef = useRef<number | null>(null);
  const pendingPreviewRef = useRef<Record<string, unknown> | null>(null);
  const stateRef = useRef({
    geometry,
    editable,
    dragMode,
    snap,
    selectedKey,
    onPreview,
    onCommit,
    onSelect,
  });
  stateRef.current.geometry = geometry;
  stateRef.current.editable = editable;
  stateRef.current.dragMode = dragMode;
  stateRef.current.snap = snap;
  stateRef.current.selectedKey = selectedKey;
  stateRef.current.onPreview = onPreview;
  stateRef.current.onCommit = onCommit;
  stateRef.current.onSelect = onSelect;

  useEffect(() => {
    const dom = gl.domElement;
    // Bắt pointerdown ở phần tử cha (pha capture) để chặn trước OrbitControls
    // đang lắng nghe trên chính canvas; nhờ vậy kéo tay nắm không làm xoay camera.
    const captureTarget = dom.parentElement ?? dom;
    const controls = new OrbitControls(camera, dom);
    controlsRef.current = controls;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minDistance = 2;
    controls.maxDistance = 80;
    controls.target.set(0, 0, 0);
    controls.update();

    const toNdc = (event: PointerEvent, rect: DOMRect) => ({
      x: ((event.clientX - rect.left) / rect.width) * 2 - 1,
      y: -((event.clientY - rect.top) / rect.height) * 2 + 1,
    });

    const flushPreview = () => {
      frameRef.current = null;
      const next = pendingPreviewRef.current;
      pendingPreviewRef.current = null;
      if (next) stateRef.current.onPreview(next);
    };

    const onPointerDown = (event: PointerEvent) => {
      const current = stateRef.current;
      if (!current.editable) return;
      if (event.pointerType === "mouse" && event.button !== 0) return;
      const rect = dom.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const ndc = toNdc(event, rect);
      const handles = collectDragHandles(current.geometry);
      const thresholdPx =
        event.pointerType === "touch" || event.pointerType === "pen" ? 32 : 20;
      const handle = pickDragHandle(ndc, camera, handles, rect.width, rect.height, {
        thresholdPx,
        selectedKey: current.selectedKey,
      });
      if (!handle) return;
      event.stopImmediatePropagation();
      event.preventDefault();
      controls.enabled = false;
      activeRef.current = {
        pointerId: event.pointerId,
        handle,
        baseGeometry: current.geometry,
        workingGeometry: current.geometry,
        start: handle.position,
      };
      try {
        captureTarget.setPointerCapture(event.pointerId);
      } catch {
        // Một số trình duyệt cũ không hỗ trợ pointer capture.
      }
      current.onSelect(handle.key);
    };

    const onPointerMove = (event: PointerEvent) => {
      const active = activeRef.current;
      if (!active || event.pointerId !== active.pointerId) return;
      const current = stateRef.current;
      const rect = dom.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      event.preventDefault();
      const position = positionForDrag(
        toNdc(event, rect),
        camera,
        active.start,
        current.dragMode
      );
      if (!position) return;
      const next = applyDragToGeometry(active.baseGeometry, active.handle, position, {
        mode: current.dragMode,
        snap: current.snap,
      });
      if (next.geometry === active.workingGeometry) return;
      active.workingGeometry = next.geometry;
      pendingPreviewRef.current = next.geometry;
      if (frameRef.current === null) {
        frameRef.current = window.requestAnimationFrame(flushPreview);
      }
    };

    const finish = (event: PointerEvent, commit: boolean) => {
      const active = activeRef.current;
      if (!active || event.pointerId !== active.pointerId) return;
      activeRef.current = null;
      if (frameRef.current !== null) {
        window.cancelAnimationFrame(frameRef.current);
        frameRef.current = null;
      }
      pendingPreviewRef.current = null;
      try {
        if (captureTarget.hasPointerCapture(event.pointerId)) {
          captureTarget.releasePointerCapture(event.pointerId);
        }
      } catch {
        // Bỏ qua nếu trình duyệt không có pointer capture.
      }
      controls.enabled = true;
      const current = stateRef.current;
      const working = active.workingGeometry;
      if (working !== active.baseGeometry) {
        if (commit) {
          current.onPreview(working);
          current.onCommit(working);
        } else {
          current.onPreview(active.baseGeometry);
        }
      }
    };
    const onPointerUp = (event: PointerEvent) => finish(event, true);
    const onPointerCancel = (event: PointerEvent) => finish(event, true);

    captureTarget.addEventListener("pointerdown", onPointerDown, true);
    captureTarget.addEventListener("pointermove", onPointerMove, true);
    captureTarget.addEventListener("pointerup", onPointerUp, true);
    captureTarget.addEventListener("pointercancel", onPointerCancel, true);
    return () => {
      captureTarget.removeEventListener("pointerdown", onPointerDown, true);
      captureTarget.removeEventListener("pointermove", onPointerMove, true);
      captureTarget.removeEventListener("pointerup", onPointerUp, true);
      captureTarget.removeEventListener("pointercancel", onPointerCancel, true);
      if (frameRef.current !== null) window.cancelAnimationFrame(frameRef.current);
      activeRef.current = null;
      controls.dispose();
      controlsRef.current = null;
    };
  }, [camera, gl]);

  return null;
}

/** Thanh công cụ nổi trên hình 3D khi bật chế độ kéo. */
export function Geometry3DEditToolbar({
  dragMode,
  onDragModeChange,
  snap,
  onSnapToggle,
  canUndo = false,
  canRedo = false,
  onUndo,
  onRedo,
  onReset,
}: {
  dragMode: DragMode;
  onDragModeChange: (mode: DragMode) => void;
  snap: boolean;
  onSnapToggle: () => void;
  canUndo?: boolean;
  canRedo?: boolean;
  onUndo?: () => void;
  onRedo?: () => void;
  onReset?: () => void;
}) {
  const buttonBase =
    "inline-flex min-h-[30px] items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition disabled:cursor-not-allowed disabled:opacity-40";
  const activeClass = "bg-primary-600 text-white";
  const idleClass = "text-slate-200 hover:bg-slate-700";
  return (
    <div
      data-testid="geometry3d-edit-toolbar"
      className="pointer-events-auto flex max-w-full flex-wrap items-center gap-0.5 rounded-lg border border-slate-600/70 bg-slate-900/90 p-1 shadow-lg backdrop-blur-sm"
    >
      <button
        type="button"
        onClick={() => onDragModeChange("xy")}
        aria-pressed={dragMode === "xy"}
        className={`${buttonBase} ${dragMode === "xy" ? activeClass : idleClass}`}
      >
        Ngang (x,y)
      </button>
      <button
        type="button"
        onClick={() => onDragModeChange("z")}
        aria-pressed={dragMode === "z"}
        className={`${buttonBase} ${dragMode === "z" ? activeClass : idleClass}`}
      >
        Đứng (z)
      </button>
      <button
        type="button"
        onClick={onSnapToggle}
        aria-pressed={snap}
        className={`${buttonBase} ${snap ? "bg-amber-400/20 text-amber-200" : idleClass}`}
        title="Bật/tắt bám lưới 0,25"
      >
        Snap
      </button>
      <span className="mx-0.5 h-4 w-px bg-slate-600" aria-hidden="true" />
      <button
        type="button"
        onClick={onUndo}
        disabled={!canUndo || !onUndo}
        aria-label="Hoàn tác"
        title="Hoàn tác"
        className={`${buttonBase} ${idleClass}`}
      >
        <Undo2 className="h-3.5 w-3.5" />
      </button>
      <button
        type="button"
        onClick={onRedo}
        disabled={!canRedo || !onRedo}
        aria-label="Làm lại"
        title="Làm lại"
        className={`${buttonBase} ${idleClass}`}
      >
        <Redo2 className="h-3.5 w-3.5" />
      </button>
      <button
        type="button"
        onClick={onReset}
        disabled={!onReset}
        aria-label="Đặt lại hình"
        title="Đặt lại về hình ban đầu"
        className={`${buttonBase} ${idleClass}`}
      >
        <RotateCcw className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}

function formatDragCoordinate(value: number): string {
  const rounded = Number(value.toFixed(2));
  return String(Object.is(rounded, -0) ? 0 : rounded);
}

function expressionPreview(expression: VizExpression | undefined): string {
  if (!expression) return "";
  if (expression.kind === "explicit") return `z = ${expression.expression}`;
  if (expression.kind === "parametric") {
    return `(${expression.x_expression}, ${expression.y_expression}, ${expression.z_expression ?? "0"})`;
  }
  if (expression.kind === "parametric_surface") {
    return `(${expression.x_expression}, ${expression.y_expression}, ${expression.z_expression ?? "0"})`;
  }
  return expression.expression;
}

/**
 * Renderer 3D dùng three.js + @react-three/fiber: mặt z = f(x, y), mặt tham số,
 * mặt ẩn, đường cong tham số và hình khối 3D. Lazy-load để chunk three.js chỉ
 * tải khi gặp hình 3D.
 */
export default function Graph3DCanvas({
  spec,
  samples,
  markers,
  height = 360,
  editable = false,
  onGeometryCommit,
  canUndo = false,
  canRedo = false,
  onUndo,
  onRedo,
  onReset,
}: Graph3DCanvasProps) {
  const supported = useMemo(() => webglAvailable(), []);
  const isGeometry = spec.kind === "geometry3d";
  const expressions = (spec.expressions ?? []).filter((item) => item.visible);
  const hasSamples = expressions.some(
    (expression) => (samples[expression.id]?.length ?? 0) > 0
  );
  const [draftGeometry, setDraftGeometry] = useState<Record<string, unknown>>(
    () => spec.geometry ?? {}
  );
  const [dragMode, setDragMode] = useState<DragMode>("xy");
  const [snap, setSnap] = useState(true);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  // Hình mới từ backend/preset/undo thì bỏ bản xem trước đang kéo dở.
  useEffect(() => {
    setDraftGeometry(spec.geometry ?? {});
  }, [spec.geometry]);

  const editableActive = Boolean(editable && isGeometry && onGeometryCommit);
  const displayGeometry = editableActive ? draftGeometry : spec.geometry ?? {};
  const handles = useMemo(
    () => (editableActive ? collectDragHandles(displayGeometry) : []),
    [displayGeometry, editableActive]
  );
  const selectedHandle = editableActive && selectedKey
    ? handles.find((handle) => handle.key === selectedKey) ?? null
    : null;

  if (!supported) {
    return (
      <div
        data-testid="graph3d-fallback"
        className="flex w-full flex-col items-center justify-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400"
        style={{ height }}
      >
        <p className="font-semibold text-slate-700 dark:text-slate-200">
          {isGeometry ? "Chưa hiển thị được hình 3D" : "Chưa hiển thị được mặt 3D"}
        </p>
        <p>Trình duyệt hoặc thiết bị này không hỗ trợ WebGL.</p>
        {expressions[0] ? (
          <code className="rounded bg-slate-100 px-2 py-1 font-mono text-[11px] dark:bg-slate-800">
            {expressionPreview(expressions[0])}
          </code>
        ) : null}
      </div>
    );
  }

  if (!isGeometry && !hasSamples) {
    return (
      <div
        data-testid="graph3d-fallback"
        className="flex w-full items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400"
        style={{ height }}
      >
        Chưa có dữ liệu hình 3D.
      </div>
    );
  }

  return (
    <div
      className="relative w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-950 dark:border-slate-700"
      style={{ height }}
      role="img"
      aria-label={spec.title || "Hình 3D tương tác"}
    >
      <Canvas camera={{ position: [7.5, 6.5, 9.5], fov: 45 }} dpr={[1, 2]}>
        <color attach="background" args={["#0f172a"]} />
        <ambientLight intensity={0.78} />
        <directionalLight position={[6, 10, 8]} intensity={1.2} />
        <directionalLight position={[-6, -4, -6]} intensity={0.4} />
        <SceneInteraction
          geometry={displayGeometry}
          editable={editableActive}
          dragMode={dragMode}
          snap={snap}
          selectedKey={selectedKey}
          onPreview={setDraftGeometry}
          onCommit={(next) => onGeometryCommit?.(next)}
          onSelect={setSelectedKey}
        />
        <axesHelper args={[5]} />
        <gridHelper args={[10, 20, "#334155", "#1e293b"]} position={[0, -0.001, 0]} />
        {isGeometry ? <SolidScene geometry={displayGeometry} /> : null}
        {selectedHandle ? (
          <mesh position={mathToThree(...selectedHandle.position)}>
            <sphereGeometry args={[0.2, 16, 16]} />
            <meshBasicMaterial
              color="#fde047"
              wireframe
              depthTest={false}
              transparent
              opacity={0.9}
            />
          </mesh>
        ) : null}
        {!isGeometry
          ? expressions.map((expression) => {
              const data = samples[expression.id] ?? [];
              if (expression.kind === "parametric") {
                return (
                  <Curve3D
                    key={expression.id}
                    segments={data}
                    color={expression.color || "#38bdf8"}
                  />
                );
              }
              if (expression.kind === "implicit") {
                return (
                  <ImplicitMesh
                    key={expression.id}
                    triangles={data}
                    color={expression.color || "#22d3ee"}
                  />
                );
              }
              return (
                <SurfaceMesh
                  key={expression.id}
                  rows={data}
                  color={expression.color || "#4f46e5"}
                />
              );
            })
          : null}
        {markers.map((marker, index) => {
          const z = typeof marker.z === "number" && Number.isFinite(marker.z) ? marker.z : 0;
          const [x, y, zz] = toThree(marker.x, marker.y, z);
          return (
            <mesh key={`${marker.kind}-${marker.x}-${marker.y}-${marker.z ?? ""}-${index}`} position={[x, y, zz]}>
              <sphereGeometry args={[0.11, 16, 16]} />
              <meshStandardMaterial color={marker.color || "#f59e0b"} />
            </mesh>
          );
        })}
      </Canvas>
      {editableActive ? (
        <div className="pointer-events-none absolute left-2 top-2 z-10 flex max-w-[calc(100%-1rem)] flex-col items-start gap-1">
          <Geometry3DEditToolbar
            dragMode={dragMode}
            onDragModeChange={setDragMode}
            snap={snap}
            onSnapToggle={() => setSnap((value) => !value)}
            canUndo={canUndo}
            canRedo={canRedo}
            onUndo={onUndo}
            onRedo={onRedo}
            onReset={onReset}
          />
          {selectedHandle ? (
            <div
              data-testid="geometry3d-drag-readout"
              className="pointer-events-none rounded-md bg-slate-950/85 px-2 py-1 font-mono text-[10px] text-amber-200"
            >
              {selectedHandle.label} (
              {formatDragCoordinate(selectedHandle.position[0])};{" "}
              {formatDragCoordinate(selectedHandle.position[1])};{" "}
              {formatDragCoordinate(selectedHandle.position[2])})
            </div>
          ) : null}
        </div>
      ) : null}
      <span className="pointer-events-none absolute bottom-2 right-3 max-w-[75%] text-right text-[10px] text-slate-400">
        {editableActive
          ? "Kéo điểm/tâm/nhãn để di chuyển · 2 ngón để xoay"
          : "Kéo để xoay · cuộn để zoom"}
      </span>
    </div>
  );
}
