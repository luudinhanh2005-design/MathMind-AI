import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Mafs,
  Coordinates,
  Line,
  Circle,
  Polygon,
  Polyline,
  Text,
  Vector,
  MovablePoint,
} from "mafs";
import "mafs/core.css";
import {
  ArrowUpRight,
  Circle as CircleIcon,
  Download,
  Eraser,
  Minus,
  MousePointer2,
  MoveUpRight,
  Shapes,
  Slash,
  Trash2,
  Type,
  Undo2,
  Redo2,
  Dot,
  Check,
} from "lucide-react";
import { Card, Button } from "../../ui";
import { ViewportReporter } from "../MafsViewport";
import {
  GEOMETRY_STORAGE_KEY,
  defaultGeometryDocument,
  type GeoPoint,
  type GeometryDocument,
  type GeometryTool as Tool,
  type GeoElement,
  type ViewportRange,
} from "../../../types/studio";
import { loadJSON, saveJSON } from "../../../lib/studioStorage";
import {
  angleAt,
  distance,
  midpoint,
  pointInPolygon,
  pointSegmentDistance,
  polygonArea,
  polygonPerimeter,
  snapPoint,
  type Vec2,
} from "../../../lib/geometry";
import { formatNumber } from "../../../lib/graphing";
import { downloadPng, downloadSvg } from "../../../lib/exportSvg";
import { toast } from "../../Toast";

const POINT_PALETTE = ["#4f46e5", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6", "#ec4899", "#0ea5e9"];
const TOOL_DEFS: { id: Tool; label: string; icon: typeof MousePointer2 }[] = [
  { id: "select", label: "Chọn", icon: MousePointer2 },
  { id: "point", label: "Điểm", icon: Dot },
  { id: "segment", label: "Đoạn thẳng", icon: Minus },
  { id: "line", label: "Đường thẳng", icon: Slash },
  { id: "ray", label: "Tia", icon: ArrowUpRight },
  { id: "circle", label: "Đường tròn", icon: CircleIcon },
  { id: "polygon", label: "Đa giác", icon: Shapes },
  { id: "angle", label: "Góc", icon: Shapes },
  { id: "vector", label: "Vectơ", icon: MoveUpRight },
  { id: "label", label: "Nhãn", icon: Type },
  { id: "erase", label: "Xoá", icon: Eraser },
];

function toVec(point: Vec2): [number, number] {
  return [point.x, point.y];
}

function nextLabel(existing: string[]): string {
  const used = new Set(existing.map((label) => label.toUpperCase()));
  for (let i = 0; i < 26; i += 1) {
    const letter = String.fromCharCode(65 + i);
    if (!used.has(letter)) return letter;
  }
  let index = 1;
  while (used.has(`P${index}`)) index += 1;
  return `P${index}`;
}

function distanceToLine(p: Vec2, a: Vec2, b: Vec2): number {
  const abx = b.x - a.x;
  const aby = b.y - a.y;
  const length = Math.hypot(abx, aby);
  if (length === 0) return distance(p, a);
  return Math.abs((p.x - a.x) * aby - (p.y - a.y) * abx) / length;
}

function distanceToRay(p: Vec2, a: Vec2, b: Vec2): number {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy;
  if (lengthSquared === 0) return distance(p, a);
  const t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / lengthSquared;
  if (t < 0) return distance(p, a);
  return distance(p, { x: a.x + t * dx, y: a.y + t * dy });
}

export function GeometryTool() {
  const [doc, setDoc] = useState<GeometryDocument>(() =>
    loadJSON(GEOMETRY_STORAGE_KEY, defaultGeometryDocument())
  );
  const [tool, setTool] = useState<Tool>("select");
  const [pendingPointIds, setPendingPointIds] = useState<string[]>([]);
  const [cursor, setCursor] = useState<Vec2 | null>(null);
  const [selectedPointId, setSelectedPointId] = useState<string | null>(null);
  const [selectedElementId, setSelectedElementId] = useState<string | null>(null);
  const [range, setRange] = useState<ViewportRange>({ x: [-12, 12], y: [-9, 9] });
  const [historyMeta, setHistoryMeta] = useState({ past: 0, future: 0 });
  const canvasRef = useRef<HTMLDivElement | null>(null);
  const docRef = useRef(doc);
  const pastRef = useRef<GeometryDocument[]>([]);
  const futureRef = useRef<GeometryDocument[]>([]);
  const dragSnapshotRef = useRef<GeometryDocument | null>(null);
  const structuralActionRef = useRef(false);

  const setDocBoth = useCallback((next: GeometryDocument) => {
    docRef.current = next;
    setDoc(next);
  }, []);

  const apply = useCallback(
    (updater: (current: GeometryDocument) => GeometryDocument, record = true) => {
      const next = updater(docRef.current);
      if (record) {
        pastRef.current = [...pastRef.current.slice(-49), docRef.current];
        futureRef.current = [];
        structuralActionRef.current = true;
        setHistoryMeta({ past: pastRef.current.length, future: 0 });
      }
      setDocBoth(next);
      return next;
    },
    [setDocBoth]
  );

  const undo = useCallback(() => {
    const previous = pastRef.current[pastRef.current.length - 1];
    if (!previous) return;
    pastRef.current = pastRef.current.slice(0, -1);
    futureRef.current = [docRef.current, ...futureRef.current];
    setDocBoth(previous);
    setSelectedPointId(null);
    setSelectedElementId(null);
    setPendingPointIds([]);
    setHistoryMeta({ past: pastRef.current.length, future: futureRef.current.length });
  }, [setDocBoth]);

  const redo = useCallback(() => {
    const [next, ...rest] = futureRef.current;
    if (!next) return;
    futureRef.current = rest;
    pastRef.current = [...pastRef.current, docRef.current];
    setDocBoth(next);
    setSelectedPointId(null);
    setSelectedElementId(null);
    setPendingPointIds([]);
    setHistoryMeta({ past: pastRef.current.length, future: futureRef.current.length });
  }, [setDocBoth]);

  useEffect(() => {
    const timer = window.setTimeout(() => saveJSON(GEOMETRY_STORAGE_KEY, doc), 400);
    return () => window.clearTimeout(timer);
  }, [doc]);

  const tolerance = useMemo(() => {
    const span = Math.max(1, range.x[1] - range.x[0]);
    return Math.min(1.5, Math.max(0.25, span / 40));
  }, [range]);

  const nearestPointId = useCallback(
    (world: Vec2) => {
      let bestId: string | null = null;
      let best = Number.POSITIVE_INFINITY;
      for (const point of docRef.current.points) {
        const d = distance(world, point);
        if (d < tolerance && d < best) {
          best = d;
          bestId = point.id;
        }
      }
      return bestId;
    },
    [tolerance]
  );

  const ensurePoint = useCallback(
    (world: Vec2): string => {
      const existing = nearestPointId(world);
      if (existing) return existing;
      const snapped = snapPoint(world, {
        grid: docRef.current.snap,
        points: docRef.current.points,
        threshold: tolerance,
      });
      const label = nextLabel(docRef.current.points.map((p) => p.label));
      const point: GeoPoint = {
        id: `pt-${Date.now()}-${Math.round(Math.random() * 1e4)}`,
        x: snapped.point.x,
        y: snapped.point.y,
        label,
        color: POINT_PALETTE[docRef.current.points.length % POINT_PALETTE.length],
      };
      apply((current) => ({ ...current, points: [...current.points, point] }));
      return point.id;
    },
    [apply, nearestPointId, tolerance]
  );

  const addElement = useCallback(
    (element: Omit<GeoElement, "id"> & { id?: string }) => {
      const full: GeoElement = { ...element, id: element.id ?? `el-${Date.now()}-${Math.round(Math.random() * 1e4)}` };
      apply((current) => ({ ...current, elements: [...current.elements, full] }));
      return full.id;
    },
    [apply]
  );

  const deletePoint = useCallback(
    (id: string) => {
      apply((current) => ({
        ...current,
        points: current.points.filter((p) => p.id !== id),
        elements: current.elements.filter((el) => !el.pointIds.includes(id)),
      }));
      setSelectedPointId(null);
    },
    [apply]
  );

  const deleteElement = useCallback(
    (id: string) => {
      apply((current) => ({
        ...current,
        elements: current.elements.filter((el) => el.id !== id),
      }));
      setSelectedElementId(null);
    },
    [apply]
  );

  const clearAll = () => {
    if (window.confirm("Xoá toàn bộ hình vẽ?")) {
      apply(() => ({ points: [], elements: [], snap: docRef.current.snap, showGrid: docRef.current.showGrid }));
      setSelectedPointId(null);
      setSelectedElementId(null);
      setPendingPointIds([]);
    }
  };

  const elementHit = useCallback(
    (world: Vec2): string | null => {
      const current = docRef.current;
      for (let i = current.elements.length - 1; i >= 0; i -= 1) {
        const element = current.elements[i];
        const pts = element.pointIds
          .map((id) => current.points.find((p) => p.id === id))
          .filter((p): p is GeoPoint => Boolean(p));
        if (element.type === "label") {
          if (element.x !== undefined && element.y !== undefined) {
            if (distance(world, { x: element.x, y: element.y }) < tolerance * 1.5) return element.id;
          }
          continue;
        }
        if (pts.length < 2) continue;
        if (element.type === "circle") {
          const [center, through] = pts;
          const radius = distance(center, through);
          if (Math.abs(distance(world, center) - radius) < tolerance) return element.id;
          continue;
        }
        if (element.type === "polygon") {
          const polygonPts = pts;
          if (pointInPolygon(world, polygonPts)) return element.id;
          for (let j = 0; j < polygonPts.length; j += 1) {
            const next = polygonPts[(j + 1) % polygonPts.length];
            if (pointSegmentDistance(world, polygonPts[j], next) < tolerance) return element.id;
          }
          continue;
        }
        if (element.type === "line") {
          if (distanceToLine(world, pts[0], pts[1]) < tolerance) return element.id;
          continue;
        }
        if (element.type === "ray") {
          if (distanceToRay(world, pts[0], pts[1]) < tolerance) return element.id;
          continue;
        }
        for (let j = 0; j + 1 < pts.length; j += 1) {
          if (pointSegmentDistance(world, pts[j], pts[j + 1]) < tolerance) return element.id;
        }
      }
      return null;
    },
    [tolerance]
  );

  const handleCanvasClick = useCallback(
    (point: [number, number]) => {
      const world = { x: point[0], y: point[1] };
      structuralActionRef.current = false;
      const nearestId = nearestPointId(world);

      if (tool === "erase") {
        if (nearestId) {
          deletePoint(nearestId);
          return;
        }
        const hit = elementHit(world);
        if (hit) deleteElement(hit);
        return;
      }

      if (tool === "select") {
        const hit = elementHit(world);
        if (hit) {
          setSelectedElementId(hit);
          setSelectedPointId(null);
        } else if (nearestId) {
          setSelectedPointId(nearestId);
          setSelectedElementId(null);
        } else {
          setSelectedPointId(null);
          setSelectedElementId(null);
        }
        return;
      }

      if (tool === "label") {
        const snapped = snapPoint(world, { grid: docRef.current.snap });
        apply((current) => ({
          ...current,
          elements: [
            ...current.elements,
            {
              id: `lbl-${Date.now()}`,
              type: "label",
              pointIds: [],
              x: snapped.point.x,
              y: snapped.point.y,
              text: "Nhãn",
              color: "#475569",
              weight: 1,
              fillOpacity: 0,
            },
          ],
        }));
        return;
      }

      const id = ensurePoint(world);

      if (tool === "point") {
        setSelectedPointId(id);
        setSelectedElementId(null);
        return;
      }

      if (tool === "polygon") {
        const currentPending = pendingPointIds;
        if (currentPending.length >= 3 && currentPending[0] === id) {
          apply((docNow) => ({
            ...docNow,
            elements: [
              ...docNow.elements,
              {
                id: `el-${Date.now()}`,
                type: "polygon",
                pointIds: currentPending,
                color: "#4f46e5",
                weight: 2.5,
                fillOpacity: 0.18,
              },
            ],
          }));
          setPendingPointIds([]);
          return;
        }
        if (!currentPending.includes(id)) {
          setPendingPointIds([...currentPending, id]);
        }
        return;
      }

      const next = [...pendingPointIds, id];
      if (tool === "angle") {
        if (next.length === 3) {
          apply((docNow) => ({
            ...docNow,
            elements: [
              ...docNow.elements,
              {
                id: `el-${Date.now()}`,
                type: "angle",
                pointIds: next,
                color: "#f59e0b",
                weight: 2,
                fillOpacity: 0,
              },
            ],
          }));
          setPendingPointIds([]);
          return;
        }
        setPendingPointIds(next);
        return;
      }

      if (next.length === 2) {
        const color = tool === "vector" ? "#10b981" : "#4f46e5";
        const type =
          tool === "segment" || tool === "line" || tool === "ray" || tool === "vector" || tool === "circle"
            ? tool
            : "segment";
        addElement({
          type,
          pointIds: next,
          color,
          weight: 2.5,
          fillOpacity: tool === "circle" ? 0 : 0.12,
        });
        setPendingPointIds([]);
        return;
      }
      setPendingPointIds(next);
    },
    [addElement, apply, deleteElement, deletePoint, elementHit, ensurePoint, nearestPointId, pendingPointIds, tool]
  );

  const movePoint = useCallback(
    (id: string, position: [number, number]) => {
      const snapped = snapPoint(
        { x: position[0], y: position[1] },
        {
          grid: docRef.current.snap,
          points: docRef.current.points,
          threshold: tolerance,
          excludeId: id,
        }
      );
      apply(
        (current) => ({
          ...current,
          points: current.points.map((point) =>
            point.id === id ? { ...point, x: snapped.point.x, y: snapped.point.y } : point
          ),
        }),
        false
      );
    },
    [apply, tolerance]
  );

  const finishPolygon = useCallback(() => {
    if (pendingPointIds.length >= 3) {
      apply((current) => ({
        ...current,
        elements: [
          ...current.elements,
          {
            id: `el-${Date.now()}`,
            type: "polygon",
            pointIds: pendingPointIds,
            color: "#4f46e5",
            weight: 2.5,
            fillOpacity: 0.18,
          },
        ],
      }));
      setPendingPointIds([]);
    }
  }, [apply, pendingPointIds]);

  const exportPng = async () => {
    const ok = await downloadPng(canvasRef.current, "mathmind-hinh-hoc");
    toast(ok ? "Đã tải ảnh PNG" : "Không xuất được ảnh PNG", ok ? "success" : "error");
  };

  const exportSvg = () => {
    const ok = downloadSvg(canvasRef.current, "mathmind-hinh-hoc");
    toast(ok ? "Đã tải SVG" : "Không xuất được SVG", ok ? "success" : "error");
  };

  const pointsMap = useMemo(
    () => new Map(doc.points.map((point) => [point.id, point])),
    [doc.points]
  );

  const selectedPoint = selectedPointId ? pointsMap.get(selectedPointId) ?? null : null;
  const selectedElement = selectedElementId
    ? doc.elements.find((element) => element.id === selectedElementId) ?? null
    : null;

  const toolHint = useMemo(() => {
    switch (tool) {
      case "point": return "Bấm để đặt điểm. Kéo điểm để di chuyển.";
      case "segment": return "Bấm 2 điểm để tạo đoạn thẳng.";
      case "line": return "Bấm 2 điểm để tạo đường thẳng (vô hạn).";
      case "ray": return "Bấm điểm gốc rồi điểm hướng tạo tia.";
      case "circle": return "Bấm tâm rồi một điểm trên đường tròn.";
      case "polygon": return "Bấm lần lượt các đỉnh, bấm đỉnh đầu tiên hoặc nút ✓ để khép.";
      case "angle": return "Bấm 3 điểm: điểm đầu – đỉnh – điểm cuối.";
      case "vector": return "Bấm điểm đầu và điểm cuối của vectơ.";
      case "label": return "Bấm lên canvas để đặt nhãn chữ.";
      case "erase": return "Bấm vào điểm hoặc hình để xoá.";
      default: return "Bấm để chọn. Kéo điểm để di chuyển.";
    }
  }, [tool]);

  const pendingVectors = useMemo(() => {
    const ids = pendingPointIds;
    const pts = ids.map((id) => pointsMap.get(id)).filter((p): p is GeoPoint => Boolean(p));
    const cursorVec = cursor;
    return { pts, cursorVec };
  }, [pendingPointIds, pointsMap, cursor]);

  const selectedElementInfo = useMemo(() => {
    if (!selectedElement) return null;
    const pts = selectedElement.pointIds
      .map((id) => pointsMap.get(id))
      .filter((p): p is GeoPoint => Boolean(p));
    switch (selectedElement.type) {
      case "circle": {
        const radius = pts.length >= 2 ? distance(pts[0], pts[1]) : 0;
        return [`Bán kính ${formatNumber(radius)}`, `Chu vi ${formatNumber(2 * Math.PI * radius)}`, `Diện tích ${formatNumber(Math.PI * radius * radius)}`];
      }
      case "polygon":
        return [`Số đỉnh ${pts.length}`, `Chu vi ${formatNumber(polygonPerimeter(pts))}`, `Diện tích ${formatNumber(polygonArea(pts))}`];
      case "angle":
        if (pts.length === 3) return [`Số đo ${formatNumber(angleAt(pts[0], pts[1], pts[2]))}°`];
        return null;
      case "segment":
      case "vector":
        if (pts.length >= 2) return [`Độ dài ${formatNumber(distance(pts[0], pts[1]))}`, `Trung điểm (${formatNumber(midpoint(pts[0], pts[1]).x)}, ${formatNumber(midpoint(pts[0], pts[1]).y)})`];
        return null;
      default:
        return null;
    }
  }, [selectedElement, pointsMap]);

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
      {/* Bảng điều khiển */}
      <div className="space-y-4 xl:col-span-4">
        <Card className="p-4">
          <div className="mb-2 flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Công cụ</h3>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={undo}
                disabled={historyMeta.past === 0}
                className="rounded p-1.5 text-slate-500 hover:bg-slate-100 disabled:opacity-40 dark:hover:bg-slate-800"
                aria-label="Hoàn tác"
                title="Hoàn tác"
              >
                <Undo2 className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={redo}
                disabled={historyMeta.future === 0}
                className="rounded p-1.5 text-slate-500 hover:bg-slate-100 disabled:opacity-40 dark:hover:bg-slate-800"
                aria-label="Làm lại"
                title="Làm lại"
              >
                <Redo2 className="h-4 w-4" />
              </button>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {TOOL_DEFS.map((definition) => {
              const Icon = definition.icon;
              const active = tool === definition.id;
              return (
                <button
                  key={definition.id}
                  type="button"
                  onClick={() => {
                    setTool(definition.id);
                    setPendingPointIds([]);
                  }}
                  aria-pressed={active}
                  title={definition.label}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                    active
                      ? "border-primary-600 bg-primary-600 text-white"
                      : "border-slate-200 bg-white text-slate-600 hover:border-primary-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {definition.label}
                </button>
              );
            })}
          </div>
          <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">{toolHint}</p>
          {tool === "polygon" && pendingPointIds.length >= 3 && (
            <Button size="sm" className="mt-2 w-full" onClick={finishPolygon}>
              <Check className="h-4 w-4" /> Hoàn tất đa giác ({pendingPointIds.length} đỉnh)
            </Button>
          )}
          <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800">
            <label className="inline-flex cursor-pointer items-center gap-1.5">
              <input
                type="checkbox"
                checked={doc.snap}
                onChange={(event) =>
                  apply((current) => ({ ...current, snap: event.target.checked }))
                }
              />
              Snap lưới/điểm
            </label>
            <label className="inline-flex cursor-pointer items-center gap-1.5">
              <input
                type="checkbox"
                checked={doc.showGrid}
                onChange={(event) =>
                  apply((current) => ({ ...current, showGrid: event.target.checked }))
                }
              />
              Lưới
            </label>
            <button
              type="button"
              onClick={clearAll}
              className="ml-auto inline-flex items-center gap-1 text-red-500 hover:underline"
            >
              <Trash2 className="h-3.5 w-3.5" /> Xoá hết
            </button>
          </div>
        </Card>

        {/* Thông tin chọn */}
        <Card className="p-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
            Thông tin
          </h3>
          {selectedPoint ? (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2">
                <span className="h-3 w-3 rounded-full" style={{ backgroundColor: selectedPoint.color }} />
                <input
                  value={selectedPoint.label}
                  onChange={(event) =>
                    apply((current) => ({
                      ...current,
                      points: current.points.map((point) =>
                        point.id === selectedPoint.id ? { ...point, label: event.target.value } : point
                      ),
                    }))
                  }
                  className="h-8 w-20 rounded border border-slate-200 bg-transparent px-2 text-xs dark:border-slate-700"
                  aria-label="Tên điểm"
                />
                <span className="text-xs text-slate-400">điểm</span>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs text-slate-600 dark:text-slate-300">
                <label>
                  x
                  <input
                    type="number"
                    step="0.5"
                    value={selectedPoint.x}
                    onChange={(event) =>
                      apply((current) => ({
                        ...current,
                        points: current.points.map((point) =>
                          point.id === selectedPoint.id ? { ...point, x: Number(event.target.value) } : point
                        ),
                      }))
                    }
                    className="mt-0.5 h-8 w-full rounded border border-slate-200 bg-transparent px-2 dark:border-slate-700"
                  />
                </label>
                <label>
                  y
                  <input
                    type="number"
                    step="0.5"
                    value={selectedPoint.y}
                    onChange={(event) =>
                      apply((current) => ({
                        ...current,
                        points: current.points.map((point) =>
                          point.id === selectedPoint.id ? { ...point, y: Number(event.target.value) } : point
                        ),
                      }))
                    }
                    className="mt-0.5 h-8 w-full rounded border border-slate-200 bg-transparent px-2 dark:border-slate-700"
                  />
                </label>
              </div>
              <Button variant="ghost" size="sm" className="w-full text-red-500" onClick={() => deletePoint(selectedPoint.id)}>
                <Eraser className="h-4 w-4" /> Xoá điểm {selectedPoint.label}
              </Button>
            </div>
          ) : selectedElement ? (
            <div className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <div className="text-xs uppercase tracking-wider text-slate-400">
                {{ segment: "Đoạn thẳng", line: "Đường thẳng", ray: "Tia", circle: "Đường tròn", polygon: "Đa giác", angle: "Góc", vector: "Vectơ", label: "Nhãn" }[selectedElement.type]}
              </div>
              {selectedElement.type === "label" && (
                <input
                  value={selectedElement.text ?? ""}
                  onChange={(event) =>
                    apply((current) => ({
                      ...current,
                      elements: current.elements.map((el) =>
                        el.id === selectedElement.id ? { ...el, text: event.target.value } : el
                      ),
                    }))
                  }
                  className="input-base h-9 text-sm"
                  aria-label="Nội dung nhãn"
                />
              )}
              {selectedElementInfo?.map((line, index) => (
                <p key={index} className="font-mono text-xs">{line}</p>
              ))}
              <Button variant="ghost" size="sm" className="w-full text-red-500" onClick={() => deleteElement(selectedElement.id)}>
                <Eraser className="h-4 w-4" /> Xoá hình này
              </Button>
            </div>
          ) : (
            <p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">
              Chưa chọn gì. {toolHint}
            </p>
          )}
        </Card>

        <Card className="p-4">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
              Điểm ({doc.points.length}) · Hình ({doc.elements.length})
            </h3>
            <div className="flex gap-1">
              <Button variant="secondary" size="sm" onClick={exportPng}>
                <Download className="h-4 w-4" /> PNG
              </Button>
              <Button variant="secondary" size="sm" onClick={exportSvg}>
                <Download className="h-4 w-4" /> SVG
              </Button>
            </div>
          </div>
          <div className="flex max-h-36 flex-wrap gap-1.5 overflow-y-auto">
            {doc.points.map((point) => (
              <button
                key={point.id}
                type="button"
                onClick={() => {
                  setSelectedPointId(point.id);
                  setSelectedElementId(null);
                }}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-2 py-1 text-xs text-slate-600 transition hover:border-primary-400 dark:border-slate-700 dark:text-slate-300"
              >
                <span className="h-2 w-2 rounded-full" style={{ backgroundColor: point.color }} />
                {point.label}
              </button>
            ))}
            {doc.points.length === 0 && (
              <p className="text-xs text-slate-400">Chưa có điểm nào.</p>
            )}
          </div>
        </Card>
      </div>

      {/* Canvas */}
      <div className="xl:col-span-8">
        <Card className="p-4">
          <div
            ref={canvasRef}
            className="math-canvas relative w-full overflow-hidden rounded-lg border border-slate-200 dark:border-slate-700"
            onPointerMove={(event) => {
              const container = canvasRef.current;
              if (!container) return;
              const rect = container.getBoundingClientRect();
              const spanX = range.x[1] - range.x[0];
              const spanY = range.y[1] - range.y[0];
              setCursor({
                x: range.x[0] + ((event.clientX - rect.left) / rect.width) * spanX,
                y: range.y[0] + ((rect.bottom - event.clientY) / rect.height) * spanY,
              });
            }}
            onPointerLeave={() => setCursor(null)}
            onPointerDown={() => {
              dragSnapshotRef.current = docRef.current;
            }}
            onPointerUp={() => {
              if (structuralActionRef.current) {
                structuralActionRef.current = false;
                dragSnapshotRef.current = null;
                return;
              }
              if (dragSnapshotRef.current && dragSnapshotRef.current !== docRef.current) {
                pastRef.current = [...pastRef.current.slice(-49), dragSnapshotRef.current];
                futureRef.current = [];
                setHistoryMeta({ past: pastRef.current.length, future: 0 });
              }
              dragSnapshotRef.current = null;
            }}
          >
            <Mafs
              width="auto"
              height={560}
              viewBox={{ x: [-12, 12], y: [-9, 9] }}
              pan
              zoom={{ min: 0.05, max: 40 }}
              onClick={handleCanvasClick}
            >
              <ViewportReporter onChange={setRange} />
              <Coordinates.Cartesian
                subdivisions={doc.showGrid ? 2 : false}
                xAxis={{ lines: doc.showGrid ? undefined : false }}
                yAxis={{ lines: doc.showGrid ? undefined : false }}
              />

              {/* Hình vẽ */}
              {doc.elements.map((element) => {
                const pts = element.pointIds
                  .map((id) => pointsMap.get(id))
                  .filter((p): p is GeoPoint => Boolean(p));
                const selected = selectedElementId === element.id;
                const color = selected ? "#f59e0b" : element.color;
                const weight = selected ? element.weight + 1.5 : element.weight;
                if (element.type === "segment" && pts.length >= 2) {
                  return <Line.Segment key={element.id} point1={toVec(pts[0])} point2={toVec(pts[1])} color={color} weight={weight} />;
                }
                if (element.type === "line" && pts.length >= 2) {
                  return <Line.ThroughPoints key={element.id} point1={toVec(pts[0])} point2={toVec(pts[1])} color={color} weight={weight} />;
                }
                if (element.type === "ray" && pts.length >= 2) {
                  const dx = pts[1].x - pts[0].x;
                  const dy = pts[1].y - pts[0].y;
                  const length = Math.hypot(dx, dy) || 1;
                  const span = Math.hypot(range.x[1] - range.x[0], range.y[1] - range.y[0]);
                  const far = { x: pts[0].x + (dx / length) * span * 3, y: pts[0].y + (dy / length) * span * 3 };
                  return <Line.Segment key={element.id} point1={toVec(pts[0])} point2={toVec(far)} color={color} weight={weight} />;
                }
                if (element.type === "vector" && pts.length >= 2) {
                  return <Vector key={element.id} tail={toVec(pts[0])} tip={toVec(pts[1])} color={color} weight={weight} />;
                }
                if (element.type === "circle" && pts.length >= 2) {
                  const radius = distance(pts[0], pts[1]);
                  return <Circle key={element.id} center={toVec(pts[0])} radius={radius} color={color} weight={weight} fillOpacity={0.05} />;
                }
                if (element.type === "polygon" && pts.length >= 3) {
                  return <Polygon key={element.id} points={pts.map(toVec)} color={color} weight={weight} fillOpacity={element.fillOpacity} />;
                }
                if (element.type === "angle" && pts.length >= 3) {
                  const vertex = pts[1];
                  const a = pts[0];
                  const b = pts[2];
                  const ua = { x: a.x - vertex.x, y: a.y - vertex.y };
                  const uc = { x: b.x - vertex.x, y: b.y - vertex.y };
                  const la = Math.hypot(ua.x, ua.y) || 1;
                  const lc = Math.hypot(uc.x, uc.y) || 1;
                  const r = Math.min(1.2, la * 0.4, lc * 0.4);
                  const dir = { x: ua.x / la + uc.x / lc, y: ua.y / la + uc.y / lc };
                  const dirLength = Math.hypot(dir.x, dir.y) || 1;
                  const labelPos = {
                    x: vertex.x + (dir.x / dirLength) * r,
                    y: vertex.y + (dir.y / dirLength) * r,
                  };
                  return (
                    <g key={element.id}>
                      <Line.Segment point1={toVec(vertex)} point2={toVec(a)} color={color} weight={weight} />
                      <Line.Segment point1={toVec(vertex)} point2={toVec(b)} color={color} weight={weight} />
                      <Text x={labelPos.x} y={labelPos.y} size={13} color={color}>
                        {Math.round(angleAt(a, vertex, b))}°
                      </Text>
                    </g>
                  );
                }
                if (element.type === "label" && element.x !== undefined && element.y !== undefined) {
                  return (
                    <Text key={element.id} x={element.x} y={element.y} size={15} color={selected ? "#f59e0b" : element.color}>
                      {element.text}
                    </Text>
                  );
                }
                return null;
              })}

              {/* Xem trước khi vẽ */}
              {pendingVectors.pts.length > 0 && cursor && (
                <g>
                  <Polyline
                    points={[...pendingVectors.pts.map(toVec), toVec(cursor)]}
                    color="#94a3b8"
                    weight={2}
                    fillOpacity={0}
                  />
                </g>
              )}
              {tool === "circle" && pendingPointIds.length === 1 && cursor && pointsMap.get(pendingPointIds[0]) && (
                <Circle
                  center={toVec(pointsMap.get(pendingPointIds[0])!)}
                  radius={distance(pointsMap.get(pendingPointIds[0])!, cursor)}
                  color="#94a3b8"
                  weight={2}
                  fillOpacity={0}
                />
              )}

              {/* Điểm */}
              {doc.points.map((point) => (
                <MovablePoint
                  key={point.id}
                  point={toVec(point)}
                  color={selectedPointId === point.id ? "#f59e0b" : point.color}
                  onMove={(position) => movePoint(point.id, position)}
                  constrain={(position) => {
                    const snapped = snapPoint(
                      { x: position[0], y: position[1] },
                      {
                        grid: doc.snap,
                        points: doc.points,
                        threshold: tolerance,
                        excludeId: point.id,
                      }
                    );
                    return toVec(snapped.point);
                  }}
                />
              ))}
              {doc.points.map((point) => (
                <Text key={`label-${point.id}`} x={point.x + 0.18} y={point.y + 0.18} size={14} attach="sw">
                  {point.label}
                </Text>
              ))}
            </Mafs>
          </div>
          <p className="mt-2 text-xs text-slate-400">
            Kéo điểm để di chuyển · lăn chuột hoặc pinch để phóng to · {toolHint}
          </p>
        </Card>
      </div>
    </div>
  );
}
