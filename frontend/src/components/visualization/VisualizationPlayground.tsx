import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2, Play, Sparkles } from "lucide-react";
import { useAPI } from "../../context/APIContext";
import { VisualizationCard } from "./VisualizationCard";
import { Geometry3DBuilder } from "./Geometry3DBuilder";
import {
  evaluateVisualizationRemote,
  fetchFromExpression,
  suggestVisualizationWithAi,
} from "../../lib/visualizationApi";
import {
  buildGeometry3DFromInputs,
  geometryInputsFromSpec,
  type GeoElementInput,
  type GeoPointInput,
} from "../../lib/visualizationGeometry3d";
import { validateGeometry3DLocal } from "../../lib/geometry3dDrag";
import {
  emptyVisualizationSpec,
  type VisualizationRenderResult,
  type VisualizationSpec,
  type VizExpressionKind,
  type VizInequality,
} from "../../types/visualization";

interface Preset {
  id: string;
  label: string;
  kind?: VizExpressionKind;
  expression: string;
  x_expression?: string;
  y_expression?: string;
  z_expression?: string;
  inequality?: VizInequality;
  title: string;
  parameters?: Record<string, number>;
  space?: "2d" | "3d";
  t_range?: [number, number];
  u_range?: [number, number];
  v_range?: [number, number];
  z_range?: [number, number];
  /** Preset hình khối 3D (geometry3d). */
  solid?: Record<string, unknown>;
}

const TWO_PI = Math.PI * 2;

const PYRAMID_GEOMETRY: Record<string, unknown> = {
  points: [
    { id: "A", x: -2, y: -2, z: 0, label: "A" },
    { id: "B", x: 2, y: -2, z: 0, label: "B" },
    { id: "C", x: 2, y: 2, z: 0, label: "C" },
    { id: "D", x: -2, y: 2, z: 0, label: "D" },
    { id: "S", x: 0, y: 0, z: 3.2, label: "S" },
  ],
  elements: [
    {
      type: "polyhedron",
      faces: [
        ["A", "B", "C", "D"],
        ["S", "A", "B"],
        ["S", "B", "C"],
        ["S", "C", "D"],
        ["S", "D", "A"],
      ],
      color: "#818cf8",
    },
  ],
};

const BOX_GEOMETRY: Record<string, unknown> = {
  points: [
    { id: "A", x: -2, y: -1.5, z: 0, label: "A", color: "#38bdf8" },
    { id: "B", x: 2, y: -1.5, z: 0, label: "B", color: "#38bdf8" },
    { id: "C", x: 2, y: 1.5, z: 0, label: "C", color: "#38bdf8" },
    { id: "D", x: -2, y: 1.5, z: 0, label: "D", color: "#38bdf8" },
    { id: "A'", x: -2, y: -1.5, z: 3, label: "A'", color: "#f472b6" },
    { id: "B'", x: 2, y: -1.5, z: 3, label: "B'", color: "#f472b6" },
    { id: "C'", x: 2, y: 1.5, z: 3, label: "C'", color: "#f472b6" },
    { id: "D'", x: -2, y: 1.5, z: 3, label: "D'", color: "#f472b6" },
  ],
  elements: [
    {
      type: "polyhedron",
      faces: [
        ["A", "B", "C", "D"],
        ["A'", "B'", "C'", "D'"],
        ["A", "B", "B'", "A'"],
        ["B", "C", "C'", "B'"],
        ["C", "D", "D'", "C'"],
        ["D", "A", "A'", "D'"],
      ],
      color: "#60a5fa",
    },
  ],
};

const ROUND_SOLIDS_GEOMETRY: Record<string, unknown> = {
  points: [],
  elements: [
    { type: "sphere", center: [-2.8, 0, 1.5], radius: 1.5, color: "#f472b6" },
    {
      type: "cylinder",
      center: [0, 0, 0],
      radius: 1.25,
      height: 3,
      color: "#34d399",
    },
    { type: "cone", center: [2.8, 0, 0], radius: 1.5, height: 3, color: "#fbbf24" },
  ],
};

const PRESETS: Preset[] = [
  {
    id: "parabola",
    label: "Parabol động",
    kind: "explicit",
    expression: "a*x^2 - 2*x - 3",
    title: "Parabol y = ax² − 2x − 3",
    parameters: { a: 1 },
  },
  {
    id: "shift",
    label: "Parabol dời",
    kind: "explicit",
    expression: "a*(x - h)^2 + k",
    title: "Parabol dạng đỉnh y = a(x − h)² + k",
    parameters: { a: 1, h: 0, k: -2 },
  },
  {
    id: "sine",
    label: "Sóng sin",
    kind: "explicit",
    expression: "sin(x)",
    title: "Đồ thị y = sin(x)",
  },
  {
    id: "implicit-circle",
    label: "Đường tròn ẩn",
    kind: "implicit",
    expression: "x^2 + y^2 = 9",
    title: "Đường tròn x² + y² = 9",
  },
  {
    id: "rose",
    label: "Hoa hồng cực",
    kind: "polar",
    expression: "3*sin(2*theta)",
    title: "Đường hoa hồng r = 3sin(2θ)",
  },
  {
    id: "parametric-circle",
    label: "Đường tròn tham số",
    kind: "parametric",
    expression: "",
    x_expression: "3*cos(t)",
    y_expression: "3*sin(t)",
    title: "Đường tròn (3cos t; 3sin t)",
  },
  {
    id: "inequality",
    label: "Miền nghiệm",
    kind: "inequality",
    expression: "x^2 - 1",
    inequality: ">=",
    title: "Miền y ≥ x² − 1",
  },
  {
    id: "surface3d",
    label: "Mặt 3D",
    kind: "explicit",
    expression: "a*x^2 + y^2",
    title: "Mặt paraboloid z = a·x² + y²",
    parameters: { a: 1 },
    space: "3d",
  },
  {
    id: "curve3d",
    label: "Đường xoắn 3D",
    kind: "parametric",
    expression: "",
    x_expression: "2*cos(t)",
    y_expression: "2*sin(t)",
    z_expression: "0.5*t",
    title: "Đường xoắn ốc (2cos t; 2sin t; 0,5t)",
    space: "3d",
    t_range: [0, 4 * Math.PI],
  },
  {
    id: "parametric-surface",
    label: "Mặt cầu tham số",
    kind: "parametric_surface",
    expression: "",
    x_expression: "3*cos(u)*sin(v)",
    y_expression: "3*sin(u)*sin(v)",
    z_expression: "3*cos(v)",
    title: "Mặt cầu tham số bán kính 3",
    space: "3d",
    u_range: [0, TWO_PI],
    v_range: [0, Math.PI],
  },
  {
    id: "implicit3d",
    label: "Mặt cầu ẩn 3D",
    kind: "implicit",
    expression: "x^2 + y^2 + z^2 = 9",
    title: "Mặt cầu x² + y² + z² = 9",
    space: "3d",
    z_range: [-4, 4],
  },
  {
    id: "pyramid3d",
    label: "Hình chóp 3D",
    expression: "",
    title: "Hình chóp S.ABCD",
    solid: PYRAMID_GEOMETRY,
  },
  {
    id: "box3d",
    label: "Hình hộp 3D",
    expression: "",
    title: "Hình hộp chữ nhật ABCD.A'B'C'D'",
    solid: BOX_GEOMETRY,
  },
  {
    id: "round3d",
    label: "Cầu – trụ – nón 3D",
    expression: "",
    title: "Mặt cầu, hình trụ và hình nón",
    solid: ROUND_SOLIDS_GEOMETRY,
  },
];

/** Bỏ dấu đã kiểm chứng khi geometry vừa đổi nhưng backend chưa xác nhận lại. */
function stripVerification(
  analysis: VisualizationSpec["analysis"]
): VisualizationSpec["analysis"] {
  const next = { ...(analysis ?? {}) };
  delete next.verified_by;
  return next;
}

const isPresetTitle = (title: string, solid: boolean) =>
  PRESETS.some(
    (preset) => Boolean(preset.solid) === solid && preset.title === title
  );

const KIND_LABELS: Record<VizExpressionKind, string> = {
  explicit: "Hàm số y = f(x)",
  parametric: "Tham số (x(t), y(t))",
  polar: "Cực r = f(θ)",
  inequality: "Bất phương trình y … f(x)",
  implicit: "Ẩn f(x, y) = 0",
  parametric_surface: "Mặt tham số (x(u, v), y(u, v), z(u, v))",
};

/**
 * Playground dành cho học sinh: nhập biểu thức → backend SymPy dựng
 * VisualizationSpec v1 → thẻ tương tác với thanh trượt tham số.
 */
export function VisualizationPlayground() {
  const { baseUrl, token } = useAPI();
  const [presetId, setPresetId] = useState(PRESETS[0].id);
  const [kind, setKind] = useState<VizExpressionKind>(
    PRESETS[0].kind ?? "explicit"
  );
  const [isGeometryMode, setIsGeometryMode] = useState(false);
  const [space, setSpace] = useState<"2d" | "3d">("2d");
  const [geoPoints, setGeoPoints] = useState<GeoPointInput[]>(() =>
    geometryInputsFromSpec(PYRAMID_GEOMETRY).points
  );
  const [geoElements, setGeoElements] = useState<GeoElementInput[]>(() =>
    geometryInputsFromSpec(PYRAMID_GEOMETRY).elements
  );
  const [aiLoading, setAiLoading] = useState(false);
  const [aiNote, setAiNote] = useState("");
  const [expression, setExpression] = useState(PRESETS[0].expression);
  const [xExpression, setXExpression] = useState("cos(t)");
  const [yExpression, setYExpression] = useState("sin(t)");
  const [zExpression, setZExpression] = useState("0.5*t");
  const [tMin, setTMin] = useState(0);
  const [tMax, setTMax] = useState(TWO_PI);
  const [uMin, setUMin] = useState(0);
  const [uMax, setUMax] = useState(TWO_PI);
  const [vMin, setVMin] = useState(0);
  const [vMax, setVMax] = useState(Math.PI);
  const [inequality, setInequality] = useState<VizInequality>(">=");
  const [title, setTitle] = useState(PRESETS[0].title);
  const [parameters, setParameters] = useState<Record<string, number>>(
    PRESETS[0].parameters ?? {}
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<VisualizationRenderResult | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const [geometryStatus, setGeometryStatus] = useState<
    "idle" | "edited" | "checking"
  >("idle");
  const [historyMeta, setHistoryMeta] = useState({ past: 0, future: 0 });
  const pastGeometryRef = useRef<Record<string, unknown>[]>([]);
  const futureGeometryRef = useRef<Record<string, unknown>[]>([]);
  const geometryRef = useRef<Record<string, unknown> | null>(null);
  const baselineGeometryRef = useRef<Record<string, unknown> | null>(null);
  const resultRef = useRef<VisualizationRenderResult | null>(null);
  const geometryCheckRef = useRef<AbortController | null>(null);
  const geometryCheckSeqRef = useRef(0);

  useEffect(() => {
    resultRef.current = result;
  }, [result]);

  useEffect(
    () => () => {
      abortRef.current?.abort();
      geometryCheckRef.current?.abort();
    },
    []
  );

  const resetGeometryHistory = useCallback(
    (geometry: Record<string, unknown> | null) => {
      geometryCheckRef.current?.abort();
      geometryCheckRef.current = null;
      geometryCheckSeqRef.current += 1;
      pastGeometryRef.current = [];
      futureGeometryRef.current = [];
      geometryRef.current = geometry;
      baselineGeometryRef.current = geometry;
      setHistoryMeta({ past: 0, future: 0 });
      setGeometryStatus("idle");
    },
    []
  );

  const commitResult = useCallback(
    (payload: VisualizationRenderResult) => {
      resultRef.current = payload;
      setResult(payload);
      resetGeometryHistory(
        payload.spec.kind === "geometry3d" ? payload.spec.geometry : null
      );
    },
    [resetGeometryHistory]
  );

  const applyGeometryLocal = useCallback(
    (geometry: Record<string, unknown>) => {
      geometryRef.current = geometry;
      const current = resultRef.current;
      if (!current || current.spec.kind !== "geometry3d") return;
      const updated: VisualizationRenderResult = {
        ...current,
        spec: {
          ...current.spec,
          geometry,
          analysis: stripVerification(current.spec.analysis),
        },
      };
      resultRef.current = updated;
      setResult(updated);
      const inputs = geometryInputsFromSpec(geometry);
      setGeoPoints(inputs.points);
      setGeoElements(inputs.elements);
    },
    []
  );

  const runGeometryCheck = useCallback(
    async (
      nextGeometry: Record<string, unknown>,
      fallbackGeometry: Record<string, unknown> | null,
      options: { rollbackPast?: boolean } = {}
    ) => {
      const base = resultRef.current;
      if (!base || base.spec.kind !== "geometry3d") return;
      const seq = geometryCheckSeqRef.current + 1;
      geometryCheckSeqRef.current = seq;
      geometryCheckRef.current?.abort();
      const controller = new AbortController();
      geometryCheckRef.current = controller;
      setGeometryStatus("checking");
      const specToCheck: VisualizationSpec = {
        ...base.spec,
        geometry: nextGeometry,
      };
      try {
        const payload = await evaluateVisualizationRemote(
          { baseUrl, token, signal: controller.signal },
          specToCheck,
          {},
          false
        );
        if (controller.signal.aborted || seq !== geometryCheckSeqRef.current) return;
        const verifiedGeometry = payload.spec?.geometry ?? nextGeometry;
        geometryRef.current = verifiedGeometry;
        resultRef.current = payload;
        setResult(payload);
        const inputs = geometryInputsFromSpec(verifiedGeometry);
        setGeoPoints(inputs.points);
        setGeoElements(inputs.elements);
        setGeometryStatus("idle");
        setError("");
      } catch (err) {
        if ((err as { name?: string })?.name === "AbortError") return;
        if (seq !== geometryCheckSeqRef.current) return;
        if (fallbackGeometry) {
          if (options.rollbackPast) {
            pastGeometryRef.current = pastGeometryRef.current.slice(0, -1);
            setHistoryMeta({
              past: pastGeometryRef.current.length,
              future: futureGeometryRef.current.length,
            });
          }
          applyGeometryLocal(fallbackGeometry);
        }
        setGeometryStatus("edited");
        setError(
          err instanceof Error
            ? err.message
            : "Hình sau khi kéo chưa hợp lệ. Hãy thử lại hoặc bấm Hoàn tác."
        );
      }
    },
    [applyGeometryLocal, baseUrl, token]
  );

  const beginRequest = useCallback(() => {
    abortRef.current?.abort();
    geometryCheckRef.current?.abort();
    geometryCheckSeqRef.current += 1;
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError("");
    return controller;
  }, []);

  const run = useCallback(
    async (config: {
      kind: VizExpressionKind;
      space: "2d" | "3d";
      expression: string;
      xExpression: string;
      yExpression: string;
      zExpression: string;
      inequality: VizInequality;
      title: string;
      parameters: Record<string, number>;
      tRange: [number, number];
      uRange: [number, number];
      vRange: [number, number];
      zRange?: [number, number];
    }) => {
      const controller = beginRequest();
      const effectiveSpace: "2d" | "3d" =
        config.kind === "parametric_surface" ? "3d" : config.space;
      try {
        const payload = await fetchFromExpression(
          { baseUrl, token, signal: controller.signal },
          {
            expression: config.expression,
            kind: config.kind,
            space: effectiveSpace,
            x_expression: config.xExpression,
            y_expression: config.yExpression,
            z_expression: config.zExpression,
            inequality: config.inequality,
            title: config.title,
            parameters: config.parameters,
            t_range: config.tRange,
            u_range: config.uRange,
            v_range: config.vRange,
            z_range: config.zRange,
          }
        );
        commitResult(payload);
      } catch (err) {
        if ((err as { name?: string })?.name === "AbortError") return;
        resultRef.current = null;
        setResult(null);
        resetGeometryHistory(null);
        setError(
          err instanceof Error
            ? err.message
            : "Chưa dựng được hình. Hãy kiểm tra biểu thức và thử lại."
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    },
    [baseUrl, beginRequest, commitResult, resetGeometryHistory, token]
  );

  const runSolid = useCallback(
    async (solidTitle: string, geometry: Record<string, unknown>) => {
      const controller = beginRequest();
      const spec: VisualizationSpec = {
        ...emptyVisualizationSpec(),
        template: "solid3d",
        title: solidTitle,
        kind: "geometry3d",
        viewport: { x: [-5, 5], y: [-5, 5] },
        geometry,
        source: "studio",
      };
      try {
        const payload = await evaluateVisualizationRemote(
          { baseUrl, token, signal: controller.signal },
          spec,
          {},
          false
        );
        commitResult(payload);
      } catch (err) {
        if ((err as { name?: string })?.name === "AbortError") return;
        resultRef.current = null;
        setResult(null);
        resetGeometryHistory(null);
        setError(
          err instanceof Error
            ? err.message
            : "Chưa dựng được hình khối. Hãy kiểm tra lại dữ liệu và thử lại."
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    },
    [baseUrl, beginRequest, commitResult, resetGeometryHistory, token]
  );

  useEffect(() => {
    void run({
      kind: PRESETS[0].kind ?? "explicit",
      space: "2d",
      expression: PRESETS[0].expression,
      xExpression: "cos(t)",
      yExpression: "sin(t)",
      zExpression: "0.5*t",
      inequality: ">=",
      title: PRESETS[0].title,
      parameters: PRESETS[0].parameters ?? {},
      tRange: [0, TWO_PI],
      uRange: [0, TWO_PI],
      vRange: [0, Math.PI],
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyPreset = (preset: Preset) => {
    const nextKind = preset.kind ?? "explicit";
    const nextSpace =
      preset.space ?? (nextKind === "parametric_surface" ? "3d" : "2d");
    const tRange = preset.t_range ?? [0, TWO_PI];
    const uRange = preset.u_range ?? [0, TWO_PI];
    const vRange = preset.v_range ?? [0, Math.PI];
    setPresetId(preset.id);
    setIsGeometryMode(Boolean(preset.solid));
    setKind(nextKind);
    setSpace(nextSpace);
    setAiNote("");
    setExpression(preset.expression);
    setXExpression(preset.x_expression ?? "cos(t)");
    setYExpression(preset.y_expression ?? "sin(t)");
    setZExpression(preset.z_expression ?? "0.5*t");
    setTMin(tRange[0]);
    setTMax(tRange[1]);
    setUMin(uRange[0]);
    setUMax(uRange[1]);
    setVMin(vRange[0]);
    setVMax(vRange[1]);
    setInequality(preset.inequality ?? ">=");
    setTitle(preset.title);
    setParameters(preset.parameters ?? {});
    if (preset.solid) {
      const inputs = geometryInputsFromSpec(preset.solid);
      setGeoPoints(inputs.points);
      setGeoElements(inputs.elements);
      void runSolid(preset.title, preset.solid);
      return;
    }
    void run({
      kind: nextKind,
      space: nextSpace,
      expression: preset.expression,
      xExpression: preset.x_expression ?? "cos(t)",
      yExpression: preset.y_expression ?? "sin(t)",
      zExpression: preset.z_expression ?? "0.5*t",
      inequality: preset.inequality ?? ">=",
      title: preset.title,
      parameters: preset.parameters ?? {},
      tRange,
      uRange,
      vRange,
      zRange: preset.z_range,
    });
  };

  const submit = () => {
    setAiNote("");
    void run({
      kind,
      space: kind === "parametric_surface" ? "3d" : space,
      expression,
      xExpression,
      yExpression,
      zExpression,
      inequality,
      title: title.trim(),
      parameters,
      tRange: [tMin, tMax],
      uRange: [uMin, uMax],
      vRange: [vMin, vMax],
    });
  };

  const submitGeometry = () => {
    setAiNote("");
    const built = buildGeometry3DFromInputs(geoPoints, geoElements);
    if (built.errors.length > 0) {
      abortRef.current?.abort();
      setLoading(false);
      resultRef.current = null;
      setResult(null);
      resetGeometryHistory(null);
      setError(built.errors[0]);
      return;
    }
    void runSolid(title.trim() || "Hình khối 3D", built.geometry);
  };

  const handleGeometryCommit = useCallback(
    (nextGeometry: Record<string, unknown>) => {
      const currentResult = resultRef.current;
      if (!currentResult || currentResult.spec.kind !== "geometry3d") return;
      const previous = geometryRef.current;
      if (!previous || previous === nextGeometry) return;
      const localError = validateGeometry3DLocal(nextGeometry);
      if (localError) {
        setGeometryStatus("edited");
        setError(localError);
        return;
      }
      pastGeometryRef.current = [
        ...pastGeometryRef.current.slice(-49),
        previous,
      ];
      futureGeometryRef.current = [];
      setHistoryMeta({ past: pastGeometryRef.current.length, future: 0 });
      geometryRef.current = nextGeometry;
      applyGeometryLocal(nextGeometry);
      void runGeometryCheck(nextGeometry, previous, { rollbackPast: true });
    },
    [applyGeometryLocal, runGeometryCheck]
  );

  const applyHistoryGeometry = useCallback(
    (geometry: Record<string, unknown>, fallback: Record<string, unknown> | null) => {
      geometryRef.current = geometry;
      applyGeometryLocal(geometry);
      void runGeometryCheck(geometry, fallback);
    },
    [applyGeometryLocal, runGeometryCheck]
  );

  const undoGeometry = useCallback(() => {
    const current = geometryRef.current;
    const previous = pastGeometryRef.current[pastGeometryRef.current.length - 1];
    if (!current || !previous) return;
    pastGeometryRef.current = pastGeometryRef.current.slice(0, -1);
    futureGeometryRef.current = [current, ...futureGeometryRef.current].slice(0, 50);
    setHistoryMeta({
      past: pastGeometryRef.current.length,
      future: futureGeometryRef.current.length,
    });
    applyHistoryGeometry(previous, current);
  }, [applyHistoryGeometry]);

  const redoGeometry = useCallback(() => {
    const current = geometryRef.current;
    const [next, ...rest] = futureGeometryRef.current;
    if (!current || !next) return;
    futureGeometryRef.current = rest;
    pastGeometryRef.current = [...pastGeometryRef.current.slice(-49), current];
    setHistoryMeta({
      past: pastGeometryRef.current.length,
      future: futureGeometryRef.current.length,
    });
    applyHistoryGeometry(next, current);
  }, [applyHistoryGeometry]);

  const resetGeometry = useCallback(() => {
    const current = geometryRef.current;
    const baseline = baselineGeometryRef.current;
    if (!current || !baseline || current === baseline) return;
    pastGeometryRef.current = [
      ...pastGeometryRef.current.slice(-49),
      current,
    ];
    futureGeometryRef.current = [];
    setHistoryMeta({ past: pastGeometryRef.current.length, future: 0 });
    geometryRef.current = baseline;
    applyGeometryLocal(baseline);
    void runGeometryCheck(baseline, current, { rollbackPast: true });
  }, [applyGeometryLocal, runGeometryCheck]);

  const handleEditorKindChange = (value: string) => {
    const nextIsGeometry = value === "geometry3d";
    if (nextIsGeometry !== isGeometryMode) {
      abortRef.current?.abort();
      setLoading(false);
    }
    setAiNote("");
    setError("");
    if (nextIsGeometry) {
      setIsGeometryMode(true);
      if (title.trim() === "" || isPresetTitle(title, false)) {
        setTitle("Hình khối 3D");
      }
      return;
    }
    if (isGeometryMode) {
      setIsGeometryMode(false);
      if (
        title.trim() === "" ||
        title === "Hình khối 3D" ||
        isPresetTitle(title, true)
      ) {
        setTitle("");
      }
    }
    changeKind(value as VizExpressionKind);
  };

  const changeKind = (next: VizExpressionKind) => {
    const previous = kind;
    setKind(next);
    if (next === "parametric_surface") {
      setSpace("3d");
      setXExpression("R*cos(u)*sin(v)");
      setYExpression("R*sin(u)*sin(v)");
      setZExpression("R*cos(v)");
      setUMin(0);
      setUMax(TWO_PI);
      setVMin(0);
      setVMax(Math.PI);
    } else if (previous === "parametric_surface") {
      setSpace("2d");
      setXExpression("cos(t)");
      setYExpression("sin(t)");
      setZExpression("0.5*t");
      setTMin(0);
      setTMax(TWO_PI);
    }
  };

  const askAi = async () => {
    if (!expression.trim() || aiLoading || isGeometryMode) return;
    setAiLoading(true);
    setAiNote("");
    try {
      const effectiveSpace: "2d" | "3d" =
        kind === "parametric_surface" ? "3d" : space;
      const payload = await suggestVisualizationWithAi(
        { baseUrl, token },
        {
          expression,
          kind,
          space: effectiveSpace,
          x_expression: xExpression,
          y_expression: yExpression,
          z_expression: zExpression,
          t_range: [tMin, tMax],
          u_range: [uMin, uMax],
          v_range: [vMin, vMax],
          title: title.trim(),
        }
      );
      commitResult(payload);
      setAiNote(
        payload.spec.source === "ai_verified"
          ? "Gợi ý AI đã được SymPy kiểm chứng."
          : "Gợi ý AI không hợp lệ nên đã bỏ; đang hiển thị hình tất định."
      );
    } catch (err) {
      setAiNote(
        err instanceof Error ? err.message : "Chưa lấy được gợi ý AI, thử lại sau."
      );
    } finally {
      setAiLoading(false);
    }
  };

  const is3DPreview = space === "3d" || kind === "parametric_surface";

  return (
    <div className="grid gap-5 lg:grid-cols-[360px_minmax(0,1fr)]">
      <section className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
          <Sparkles className="h-4 w-4 text-primary-600" />
          Khám phá hình toán học
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Nhập biểu thức hoặc chọn hình khối 3D, hệ thống tính hình bằng SymPy
          rồi cho bạn kéo tham số, xoay hình, kéo điểm/tâm khối/nhãn trên hình
          3D và xem nghiệm thay đổi.
        </p>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => applyPreset(preset)}
              className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                presetId === preset.id
                  ? "border-primary-300 bg-primary-50 text-primary-700 dark:border-primary-700 dark:bg-primary-900/40 dark:text-primary-300"
                  : "border-slate-200 bg-white text-slate-600 hover:border-primary-300 hover:text-primary-600 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-300"
              }`}
            >
              {preset.label}
            </button>
          ))}
        </div>

        <div className="mt-4 space-y-3">
          <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
            Loại hình
            <select
              value={isGeometryMode ? "geometry3d" : kind}
              onChange={(event) => handleEditorKindChange(event.target.value)}
              className="input-base mt-1 w-full text-sm"
            >
              {Object.entries(KIND_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
              <option value="geometry3d">
                Hình khối 3D (tự nhập điểm &amp; phần tử)
              </option>
            </select>
          </label>

          {isGeometryMode ? (
            <Geometry3DBuilder
              points={geoPoints}
              elements={geoElements}
              onPointsChange={setGeoPoints}
              onElementsChange={setGeoElements}
            />
          ) : (
            <>
          {kind === "explicit" ||
          kind === "parametric" ||
          kind === "implicit" ? (
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
              Không gian
              <select
                value={space}
                onChange={(event) =>
                  setSpace(event.target.value as "2d" | "3d")
                }
                className="input-base mt-1 w-full text-sm"
              >
                <option value="2d">
                  {kind === "explicit"
                    ? "2D — đồ thị y = f(x)"
                    : kind === "parametric"
                      ? "2D — đường (x(t), y(t))"
                      : "2D — đường cong f(x, y) = 0"}
                </option>
                <option value="3d">
                  {kind === "explicit"
                    ? "3D — mặt z = f(x, y)"
                    : kind === "parametric"
                      ? "3D — đường cong (x(t), y(t), z(t))"
                      : "3D — mặt f(x, y, z) = 0"}
                </option>
              </select>
            </label>
          ) : null}

          {kind === "parametric" ? (
            <>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                x(t)
                <input
                  value={xExpression}
                  onChange={(event) => setXExpression(event.target.value)}
                  className="input-base mt-1 w-full font-mono text-sm"
                  placeholder="3*cos(t)"
                />
              </label>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                y(t)
                <input
                  value={yExpression}
                  onChange={(event) => setYExpression(event.target.value)}
                  className="input-base mt-1 w-full font-mono text-sm"
                  placeholder="3*sin(t)"
                />
              </label>
              {space === "3d" ? (
                <>
                  <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                    z(t)
                    <input
                      value={zExpression}
                      onChange={(event) => setZExpression(event.target.value)}
                      className="input-base mt-1 w-full font-mono text-sm"
                      placeholder="0.5*t"
                    />
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                      t từ
                      <input
                        type="number"
                        step="0.1"
                        value={tMin}
                        onChange={(event) =>
                          setTMin(Number(event.target.value) || 0)
                        }
                        className="input-base mt-1 w-full text-sm"
                      />
                    </label>
                    <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                      t đến
                      <input
                        type="number"
                        step="0.1"
                        value={tMax}
                        onChange={(event) =>
                          setTMax(Number(event.target.value) || 0)
                        }
                        className="input-base mt-1 w-full text-sm"
                      />
                    </label>
                  </div>
                </>
              ) : null}
            </>
          ) : kind === "parametric_surface" ? (
            <>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                x(u, v)
                <input
                  value={xExpression}
                  onChange={(event) => setXExpression(event.target.value)}
                  className="input-base mt-1 w-full font-mono text-sm"
                  placeholder="3*cos(u)*sin(v)"
                />
              </label>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                y(u, v)
                <input
                  value={yExpression}
                  onChange={(event) => setYExpression(event.target.value)}
                  className="input-base mt-1 w-full font-mono text-sm"
                  placeholder="3*sin(u)*sin(v)"
                />
              </label>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                z(u, v)
                <input
                  value={zExpression}
                  onChange={(event) => setZExpression(event.target.value)}
                  className="input-base mt-1 w-full font-mono text-sm"
                  placeholder="3*cos(v)"
                />
              </label>
              <div className="grid grid-cols-2 gap-2">
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                  u từ
                  <input
                    type="number"
                    step="0.1"
                    value={uMin}
                    onChange={(event) => setUMin(Number(event.target.value) || 0)}
                    className="input-base mt-1 w-full text-sm"
                  />
                </label>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                  u đến
                  <input
                    type="number"
                    step="0.1"
                    value={uMax}
                    onChange={(event) => setUMax(Number(event.target.value) || 0)}
                    className="input-base mt-1 w-full text-sm"
                  />
                </label>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                  v từ
                  <input
                    type="number"
                    step="0.1"
                    value={vMin}
                    onChange={(event) => setVMin(Number(event.target.value) || 0)}
                    className="input-base mt-1 w-full text-sm"
                  />
                </label>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                  v đến
                  <input
                    type="number"
                    step="0.1"
                    value={vMax}
                    onChange={(event) => setVMax(Number(event.target.value) || 0)}
                    className="input-base mt-1 w-full text-sm"
                  />
                </label>
              </div>
              <span className="block text-[11px] text-slate-400">
                Dùng u, v làm biến; chữ cái lạ như R, a, b sẽ thành thanh trượt
                tham số.
              </span>
            </>
          ) : (
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
              {kind === "implicit"
                ? is3DPreview
                  ? "Phương trình f(x, y, z) = 0"
                  : "Phương trình f(x, y) = 0"
                : "Biểu thức"}
              <textarea
                value={expression}
                onChange={(event) => setExpression(event.target.value)}
                rows={2}
                className="input-base mt-1 w-full font-mono text-sm"
                placeholder={
                  kind === "implicit" && is3DPreview
                    ? "x^2 + y^2 + z^2 = 9"
                    : "x^2 - 2*x - 3"
                }
              />
              <span className="mt-1 block text-[11px] text-slate-400">
                Dùng ^ cho lũy thừa, pi cho π; chữ cái lạ như a, h, k sẽ thành
                thanh trượt tham số.
              </span>
            </label>
          )}

          {kind === "inequality" ? (
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
              Dấu bất phương trình
              <select
                value={inequality}
                onChange={(event) =>
                  setInequality(event.target.value as VizInequality)
                }
                className="input-base mt-1 w-full text-sm"
              >
                <option value=">">y &gt; f(x)</option>
                <option value=">=">y ≥ f(x)</option>
                <option value="<">y &lt; f(x)</option>
                <option value="<=">y ≤ f(x)</option>
              </select>
            </label>
          ) : null}
            </>
          )}

          <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
            Tiêu đề (tùy chọn)
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              className="input-base mt-1 w-full text-sm"
              placeholder="Parabol y = x² − 4"
            />
          </label>

          <button
            type="button"
            onClick={isGeometryMode ? submitGeometry : submit}
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-primary-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {loading
              ? "Đang dựng hình..."
              : isGeometryMode
                ? "Vẽ hình khối 3D"
                : "Vẽ hình tương tác"}
          </button>

          <button
            type="button"
            onClick={() => void askAi()}
            disabled={
              isGeometryMode || aiLoading || loading || !expression.trim()
            }
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-primary-300 bg-primary-50 px-4 py-2 text-sm font-medium text-primary-700 transition hover:bg-primary-100 disabled:cursor-not-allowed disabled:opacity-60 dark:border-primary-700 dark:bg-primary-900/30 dark:text-primary-300"
          >
            {aiLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            {isGeometryMode
              ? "Gợi ý AI chỉ áp dụng cho đồ thị biểu thức"
              : aiLoading
                ? "AI đang gợi ý..."
                : "Gợi ý AI có kiểm chứng"}
          </button>

          {aiNote ? (
            <p className="text-[11px] leading-snug text-slate-500 dark:text-slate-400">
              {aiNote}
            </p>
          ) : null}

          {error ? (
            <div
              role="alert"
              className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-800 dark:bg-red-950/30 dark:text-red-300"
            >
              {error}
            </div>
          ) : null}
        </div>
      </section>

      <section className="min-w-0 space-y-4">
        {result ? (
          <VisualizationCard
            spec={result.spec}
            title={result.spec.title}
            source="studio"
            initialSamples={result.samples}
            height={380}
            editable={result.spec.kind === "geometry3d"}
            geometryStatus={geometryStatus}
            onGeometryCommit={
              result.spec.kind === "geometry3d" ? handleGeometryCommit : undefined
            }
            canUndo={historyMeta.past > 0}
            canRedo={historyMeta.future > 0}
            onUndo={undoGeometry}
            onRedo={redoGeometry}
            onReset={resetGeometry}
          />
        ) : (
          <div className="flex min-h-[320px] items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400">
            {loading
              ? "Đang tính hình bằng SymPy..."
              : "Chọn ví dụ hoặc nhập biểu thức để bắt đầu khám phá."}
          </div>
        )}
        {result && result.errors.length > 0 ? (
          <ul className="list-disc rounded-xl border border-amber-200 bg-amber-50 p-3 pl-6 text-xs text-amber-800 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
            {result.errors.map((item, index) => (
              <li key={index}>{item}</li>
            ))}
          </ul>
        ) : null}
      </section>
    </div>
  );
}

export default VisualizationPlayground;
