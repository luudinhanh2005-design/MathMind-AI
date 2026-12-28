import {
  lazy,
  Suspense,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  Check,
  Copy,
  Download,
  Eye,
  EyeOff,
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
  Square,
} from "lucide-react";
import { useAPI } from "../../context/APIContext";
import { toast } from "../Toast";
import { downloadPng, downloadSvg } from "../../lib/exportSvg";
import {
  activeMilestones,
  clampParameter,
  highlightKindsForStep,
  markerSummary,
  parameterPatch,
  parameterScope,
  visibleMarkers,
  type ParameterValues,
} from "../../lib/visualizationCore";
import type { LocalEvaluationResult } from "../../lib/visualization";
import {
  evaluateVisualizationRemote,
  recordVisualizationEvent,
  saveVisualization,
  updateVisualization,
} from "../../lib/visualizationApi";
import type {
  SavedVisualization,
  VisualizationSpec,
  VizMarker,
  VizSegments,
  VizVisibility,
} from "../../types/visualization";

const Graph2DCanvas = lazy(() => import("./Graph2DCanvas"));
const Graph3DCanvas = lazy(() => import("./Graph3DCanvas"));
const PlanarCanvas = lazy(() => import("./PlanarCanvas"));

export interface VisualizationCardProps {
  spec: VisualizationSpec;
  /** Giá trị tham số ban đầu (ghi đè spec.parameters). */
  initialParameters?: ParameterValues;
  /** Nội dung bước giải đang chọn để tô sáng marker liên quan. */
  activeStepText?: string;
  height?: number;
  compact?: boolean;
  title?: string;
  onSaved?: (item: SavedVisualization) => void;
  savedId?: number | null;
  savedVisibility?: VizVisibility;
  problemHash?: string | null;
  hideSave?: boolean;
  source?: string;
  /** Mẫu đồ thị do backend SymPy tính sẵn — fallback khi mathjs không vẽ được. */
  initialSamples?: Record<string, VizSegments>;
  /** Bật kéo điểm/tâm khối/nhãn trên hình 3D (chỉ trang Khám phá dùng). */
  editable?: boolean;
  /** Trạng thái sau khi chỉnh sửa hình 3D (chưa kiểm chứng lại / đang kiểm tra). */
  geometryStatus?: "idle" | "edited" | "checking";
  onGeometryCommit?: (geometry: Record<string, unknown>) => void;
  canUndo?: boolean;
  canRedo?: boolean;
  onUndo?: () => void;
  onRedo?: () => void;
  onReset?: () => void;
}

function updatedSpec(spec: VisualizationSpec, values: ParameterValues): VisualizationSpec {
  return {
    ...spec,
    parameters: parameterPatch(spec, values),
  };
}

function formatNumber(value: number, digits = 3): string {
  if (!Number.isFinite(value)) return "?";
  const rounded = Number(value.toFixed(digits));
  return String(Object.is(rounded, -0) ? 0 : rounded);
}

interface RunState {
  frame: number;
  progress: number;
  last: number;
  holdLeft: number;
  holdValue: number | null;
  held: Set<number>;
  paramName: string;
  initialValue: number;
  min: number;
  max: number;
  snaps: number[];
}

/**
 * Thẻ hình toán học tương tác: thanh trượt tham số, marker đổi theo thời gian
 * thực bằng mathjs, tô sáng theo bước giải, lưu/chia sẻ và xuất ảnh.
 *
 * Renderer Mafs được lazy-load để không làm nặng bundle chính.
 */
export function VisualizationCard({
  spec,
  initialParameters,
  activeStepText = "",
  height = 360,
  compact = false,
  title,
  onSaved,
  savedId = null,
  savedVisibility = "private",
  problemHash = null,
  hideSave = false,
  source,
  initialSamples,
  editable = false,
  geometryStatus = "idle",
  onGeometryCommit,
  canUndo = false,
  canRedo = false,
  onUndo,
  onRedo,
  onReset,
}: VisualizationCardProps) {
  const { baseUrl, token } = useAPI();
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [values, setValues] = useState<ParameterValues>(() =>
    parameterScope(spec, initialParameters)
  );
  const [storedId, setStoredId] = useState<number | null>(savedId);
  const [visibility, setVisibility] = useState<VizVisibility>(savedVisibility);
  const [saving, setSaving] = useState(false);
  const [updatingVisibility, setUpdatingVisibility] = useState(false);
  const [copied, setCopied] = useState(false);
  const [remote, setRemote] = useState<{
    samples: Record<string, VizSegments>;
    markers: VizMarker[];
  } | null>(null);
  const viewLoggedRef = useRef(false);
  const paramTimerRef = useRef<number | null>(null);
  const runRef = useRef<RunState | null>(null);
  const [running, setRunning] = useState(false);
  const [evaluator, setEvaluator] = useState<
    | ((
        spec: VisualizationSpec,
        overrides: ParameterValues,
        options?: { includeSamples?: boolean }
      ) => LocalEvaluationResult)
    | null
  >(null);

  // Nạp mathjs + bộ tính mẫu cục bộ theo nhu cầu (không nằm trong bundle chính).
  useEffect(() => {
    let cancelled = false;
    import("../../lib/visualization")
      .then((module) => {
        if (!cancelled) {
          setEvaluator(() => module.evaluateVisualizationLocally);
        }
      })
      .catch(() => {
        // Không có chunk cục bộ vẫn dùng được mẫu do backend tính sẵn.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Ghi nhận lượt xem một lần cho mỗi lần mở thẻ (thống kê học sinh).
  useEffect(() => {
    if (viewLoggedRef.current) return;
    viewLoggedRef.current = true;
    void recordVisualizationEvent(
      { baseUrl, token },
      {
        event_type: "view",
        visualization_id: storedId,
        detail: (title || spec.title || "").slice(0, 120),
      }
    );
  }, [baseUrl, token, storedId, spec.title, title]);

  // Hình 3D: nhờ backend SymPy tính lại lưới khi đổi tham số.
  useEffect(() => {
    if (spec.kind !== "graph3d") {
      setRemote(null);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      evaluateVisualizationRemote(
        { baseUrl, token, signal: controller.signal },
        updatedSpec(spec, values),
        values,
        true
      )
        .then((res) => {
          if (!controller.signal.aborted) {
            setRemote({ samples: res.samples, markers: res.markers });
          }
        })
        .catch(() => {
          // Giữ lưới cũ nếu chưa tính lại được.
        });
    }, 180);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [baseUrl, token, spec, values]);

  useEffect(
    () => () => {
      if (paramTimerRef.current) window.clearTimeout(paramTimerRef.current);
      const run = runRef.current;
      if (run) window.cancelAnimationFrame(run.frame);
    },
    []
  );

  // Đổi spec (ví dụ chọn ví dụ khác trong Studio) thì nạp lại tham số.
  useEffect(() => {
    setValues(parameterScope(spec, initialParameters));
    const run = runRef.current;
    if (run) {
      window.cancelAnimationFrame(run.frame);
      runRef.current = null;
      setRunning(false);
    }
  }, [spec]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setStoredId(savedId);
  }, [savedId]);

  const evaluation = useMemo<LocalEvaluationResult>(() => {
    if (spec.kind !== "graph2d") {
      if (spec.kind === "graph3d" && remote?.markers?.length) {
        return { samples: {}, markers: remote.markers };
      }
      return { samples: {}, markers: spec.markers ?? [] };
    }
    if (evaluator) {
      return evaluator(spec, values, { includeSamples: true });
    }
    return {
      samples: initialSamples ?? {},
      markers: spec.markers ?? [],
    };
  }, [evaluator, initialSamples, spec, values]);

  const highlightKinds = useMemo(
    () => highlightKindsForStep(activeStepText),
    [activeStepText]
  );

  const pristine = useMemo(
    () =>
      (spec.parameters ?? []).every(
        (parameter) =>
          Math.abs((values[parameter.name] ?? parameter.value) - parameter.value) <
          1e-9
      ),
    [spec.parameters, values]
  );

  const renderedSamples = useMemo(() => {
    const local = evaluation.samples;
    const fallback = initialSamples ?? {};
    const merged: Record<string, VizSegments> = {};
    for (const expression of spec.expressions ?? []) {
      if (spec.kind === "graph3d") {
        const remoteRows = remote?.samples?.[expression.id] ?? [];
        const fallbackRows = fallback[expression.id] ?? [];
        merged[expression.id] = remoteRows.length > 0 ? remoteRows : fallbackRows;
        continue;
      }
      const localSegments = local[expression.id] ?? [];
      if (localSegments.length > 0) {
        merged[expression.id] = localSegments;
      } else if (pristine && (fallback[expression.id]?.length ?? 0) > 0) {
        merged[expression.id] = fallback[expression.id];
      } else {
        merged[expression.id] = [];
      }
    }
    return merged;
  }, [evaluation.samples, initialSamples, pristine, remote, spec.expressions, spec.kind]);

  const markers = useMemo(() => {
    if (spec.kind === "graph3d") {
      return remote?.markers?.length ? remote.markers : spec.markers ?? [];
    }
    if (spec.kind !== "graph2d") return spec.markers ?? [];
    const sourceMarkers =
      evaluation.markers.length > 0 ? evaluation.markers : spec.markers ?? [];
    const visible = visibleMarkers(sourceMarkers, spec.viewport);
    return visible.slice(0, 24);
  }, [evaluation.markers, remote, spec.kind, spec.markers, spec.viewport]);

  const hasParameters = (spec.parameters?.length ?? 0) > 0;
  const milestones = useMemo(
    () => spec.parameter_milestones ?? [],
    [spec.parameter_milestones]
  );
  const hasMilestones = milestones.length > 0;
  const primaryParameter = spec.parameters?.[0] ?? null;
  const active = useMemo(
    () => activeMilestones(spec, values),
    [spec, values]
  );
  // Sau khi kéo hình 3D, chưa hiện dấu đã kiểm chứng cho tới khi backend trả lại kết quả mới.
  const geometryStatusActive =
    spec.kind === "geometry3d" && geometryStatus !== "idle";
  const isVerified =
    !geometryStatusActive &&
    (spec.analysis?.verified_by === "sympy" ||
      spec.analysis?.verified_by === "geometry3d" ||
      (spec.markers?.length ?? 0) > 0);

  const cancelRun = useCallback(() => {
    const run = runRef.current;
    if (run) {
      window.cancelAnimationFrame(run.frame);
      runRef.current = null;
    }
    setRunning(false);
  }, []);

  const updateParameter = useCallback(
    (name: string, rawValue: number) => {
      const parameter = spec.parameters.find((item) => item.name === name);
      if (!parameter) return;
      cancelRun();
      const snapValues = milestones
        .filter((milestone) => milestone.name === name)
        .map((milestone) => milestone.value);
      const next = clampParameter(parameter, rawValue, snapValues);
      setValues((current) => ({ ...current, [name]: next }));
      if (paramTimerRef.current) window.clearTimeout(paramTimerRef.current);
      paramTimerRef.current = window.setTimeout(() => {
        void recordVisualizationEvent(
          { baseUrl, token },
          {
            event_type: "param_change",
            visualization_id: storedId,
            detail: `${name}=${next}`,
          }
        );
      }, 700);
    },
    [baseUrl, cancelRun, milestones, spec.parameters, storedId, token]
  );

  const resetParameters = useCallback(() => {
    cancelRun();
    setValues(parameterScope(spec));
  }, [cancelRun, spec]);

  // “Chạy thử”: quét tham số từ min → max, dừng ngắn tại mỗi mốc để thấy marker sáng.
  const startRun = useCallback(() => {
    if (!primaryParameter || running) return;
    const parameter = primaryParameter;
    const snaps = milestones
      .filter((milestone) => milestone.name === parameter.name)
      .map((milestone) => milestone.value)
      .filter((value) => Number.isFinite(value))
      .sort((a, b) => a - b);
    const initialValue = values[parameter.name] ?? parameter.value;
    const state: RunState = {
      frame: 0,
      progress: 0,
      last: 0,
      holdLeft: 0,
      holdValue: null,
      held: new Set<number>(),
      paramName: parameter.name,
      initialValue,
      min: parameter.min,
      max: parameter.max,
      snaps,
    };
    runRef.current = state;
    setRunning(true);
    const duration = 3600;
    const tick = (now: number) => {
      const run = runRef.current;
      if (!run) return;
      if (!run.last) run.last = now;
      const dt = Math.min(64, Math.max(0, now - run.last));
      run.last = now;
      if (run.holdLeft > 0) {
        run.holdLeft = Math.max(0, run.holdLeft - dt);
        if (run.holdValue !== null) {
          const heldValue = run.holdValue;
          setValues((current) => ({ ...current, [run.paramName]: heldValue }));
        }
      } else {
        run.progress = Math.min(1, run.progress + dt / duration);
        const eased =
          run.progress < 0.5
            ? 2 * run.progress * run.progress
            : 1 - Math.pow(-2 * run.progress + 2, 2) / 2;
        let raw = run.min + (run.max - run.min) * eased;
        const tolerance = (run.max - run.min) * 0.018;
        let nearest: number | null = null;
        let best = Infinity;
        for (const snap of run.snaps) {
          const distance = Math.abs(raw - snap);
          if (distance < best) {
            best = distance;
            nearest = snap;
          }
        }
        if (nearest !== null && best <= tolerance) {
          raw = nearest;
          if (!run.held.has(nearest)) {
            run.held.add(nearest);
            run.holdValue = nearest;
            run.holdLeft = 520;
          }
        } else {
          run.holdValue = null;
        }
        setValues((current) => ({ ...current, [run.paramName]: raw }));
      }
      if (run.progress >= 1 && run.holdLeft <= 0) {
        const { paramName, initialValue: restoreValue } = run;
        window.cancelAnimationFrame(run.frame);
        runRef.current = null;
        setValues((current) => ({ ...current, [paramName]: restoreValue }));
        setRunning(false);
        return;
      }
      run.frame = window.requestAnimationFrame(tick);
    };
    state.frame = window.requestAnimationFrame(tick);
  }, [milestones, primaryParameter, running, values]);

  const handleSave = async () => {
    if (!token) {
      toast("Đăng nhập để lưu và chia sẻ hình này.", "info");
      return;
    }
    setSaving(true);
    try {
      const item = await saveVisualization(
        { baseUrl, token },
        {
          title: title || spec.title || "Hình minh hoạ",
          spec: updatedSpec(spec, values),
          visibility: "private",
          source: source || spec.source || "solver",
          problem_hash: problemHash,
        }
      );
      setStoredId(item.id);
      setVisibility(item.visibility);
      toast("Đã lưu hình vào tài khoản của bạn.", "success");
      void recordVisualizationEvent(
        { baseUrl, token },
        { event_type: "save", visualization_id: item.id, detail: item.title.slice(0, 120) }
      );
      onSaved?.(item);
    } catch (error) {
      toast(
        error instanceof Error ? error.message : "Chưa lưu được hình, thử lại sau.",
        "error"
      );
    } finally {
      setSaving(false);
    }
  };

  const handleVisibilityChange = async (next: VizVisibility) => {
    if (!storedId) return;
    if (!token) {
      toast("Đăng nhập để thay đổi quyền chia sẻ.", "info");
      return;
    }
    setUpdatingVisibility(true);
    try {
      const item = await updateVisualization({ baseUrl, token }, storedId, {
        visibility: next,
        spec: updatedSpec(spec, values),
      });
      setVisibility(item.visibility);
      toast(
        next === "public"
          ? "Hình đã được đặt công khai."
          : next === "unlisted"
            ? "Bất kỳ ai có link đều xem được hình."
            : "Hình chỉ còn mình bạn xem được.",
        "success"
      );
    } catch (error) {
      toast(
        error instanceof Error ? error.message : "Chưa đổi được quyền chia sẻ.",
        "error"
      );
    } finally {
      setUpdatingVisibility(false);
    }
  };

  const shareLink =
    storedId && typeof window !== "undefined"
      ? `${window.location.origin}/visualization/${storedId}`
      : "";

  const copyShareLink = async () => {
    if (!shareLink) return;
    try {
      await navigator.clipboard.writeText(shareLink);
    } catch {
      // Fallback cho trình duyệt cũ / không có clipboard API
      try {
        const area = document.createElement("textarea");
        area.value = shareLink;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        document.body.removeChild(area);
      } catch {
        toast("Không chép được link, hãy chép thủ công: " + shareLink, "info");
        return;
      }
    }
    setCopied(true);
    toast("Đã chép link chia sẻ.", "success");
    window.setTimeout(() => setCopied(false), 1800);
  };

  const exportSvgFile = () => {
    if (!downloadSvg(containerRef.current, "mathmind-hinh", "#ffffff")) {
      toast("Chưa xuất được SVG cho hình này.", "error");
    }
  };

  const exportPngFile = async () => {
    const ok = await downloadPng(containerRef.current, "mathmind-hinh", "#ffffff");
    if (!ok) toast("Chưa xuất được PNG cho hình này.", "error");
  };

  const heading = title || spec.title || "Hình minh hoạ tương tác";

  return (
    <section
      className={`overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-700 dark:bg-slate-800 ${
        compact ? "" : "sm:p-0"
      }`}
      aria-label={heading}
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3 dark:border-slate-700">
        <div className="min-w-0">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
            <Sparkles className="h-4 w-4 shrink-0 text-primary-600" />
            <span className="truncate">{heading}</span>
          </h3>
          {geometryStatusActive ? (
            <p
              role="status"
              className="mt-0.5 text-[11px] text-amber-600 dark:text-amber-400"
            >
              {geometryStatus === "checking"
                ? "Đã chỉnh sửa · đang kiểm chứng lại..."
                : "Đã chỉnh sửa — chưa kiểm chứng lại"}
            </p>
          ) : isVerified ? (
            <p className="mt-0.5 text-[11px] text-emerald-600 dark:text-emerald-400">
              {spec.kind === "graph3d"
                ? "Đã kiểm chứng bằng SymPy · kéo để xoay mặt 3D"
                : spec.kind === "geometry3d"
                  ? editable
                    ? "Đã kiểm chứng bằng SymPy · kéo điểm/tâm/nhãn để di chuyển"
                    : "Hình khối 3D · kéo để xoay"
                  : "Đã kiểm chứng bằng SymPy · kéo để xoay hình 3D"}
              {spec.source === "ai_verified" ? " · gợi ý AI đã kiểm chứng" : ""}
            </p>
          ) : spec.kind !== "graph2d" ? (
            <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
              Hình minh hoạ tương tác
            </p>
          ) : null}
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={exportSvgFile}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-primary-400 hover:text-primary-600 dark:border-slate-600 dark:text-slate-300"
            title="Tải ảnh SVG"
          >
            <Download className="h-3.5 w-3.5" /> SVG
          </button>
          <button
            type="button"
            onClick={() => void exportPngFile()}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-primary-400 hover:text-primary-600 dark:border-slate-600 dark:text-slate-300"
            title="Tải ảnh PNG"
          >
            <Download className="h-3.5 w-3.5" /> PNG
          </button>
        </div>
      </header>

      <div className="space-y-3 p-3 sm:p-4">
        {spec.caption ? (
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            {spec.caption}
          </p>
        ) : null}

        {hasParameters ? (
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-700 dark:bg-slate-900/50">
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                Khám phá tham số (what-if)
              </span>
              <div className="flex items-center gap-1">
                {hasMilestones && spec.kind === "graph2d" && primaryParameter ? (
                  <button
                    type="button"
                    onClick={running ? cancelRun : startRun}
                    aria-label={
                      running
                        ? "Dừng chạy thử tham số"
                        : "Chạy thử tham số qua các mốc"
                    }
                    className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-amber-50 px-2 py-1 text-[11px] font-medium text-amber-800 hover:bg-amber-100 dark:border-amber-500/50 dark:bg-amber-500/10 dark:text-amber-200"
                  >
                    {running ? (
                      <Square className="h-3 w-3" />
                    ) : (
                      <Play className="h-3 w-3" />
                    )}
                    {running ? "Dừng" : "Chạy thử"}
                  </button>
                ) : null}
                <button
                  type="button"
                  onClick={resetParameters}
                  className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-500 hover:bg-slate-200 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
                >
                  <RotateCcw className="h-3 w-3" /> Đặt lại
                </button>
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {spec.parameters.map((parameter) => {
                const value = values[parameter.name] ?? parameter.value;
                return (
                  <label key={parameter.name} className="block text-xs">
                    <span className="mb-1 flex items-center justify-between font-mono text-slate-700 dark:text-slate-200">
                      <span>{parameter.label || parameter.name}</span>
                      <span className="font-semibold text-primary-700 dark:text-primary-300">
                        {parameter.name} = {formatNumber(value, 3)}
                      </span>
                    </span>
                    <input
                      type="range"
                      min={parameter.min}
                      max={parameter.max}
                      step={parameter.step}
                      value={value}
                      aria-label={`Tham số ${parameter.name}`}
                      onChange={(event) =>
                        updateParameter(parameter.name, Number(event.target.value))
                      }
                      className="h-2 w-full cursor-pointer accent-primary-600"
                    />
                  </label>
                );
              })}
            </div>
            {hasMilestones ? (
              <div className="mt-3 space-y-2">
                <div
                  className="flex flex-wrap items-center gap-1.5"
                  aria-label="Các mốc tham số"
                >
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    Mốc đặc biệt:
                  </span>
                  {milestones.map((milestone, index) => {
                    const isActive = active.some(
                      (item) =>
                        item.name === milestone.name &&
                        Math.abs(item.value - milestone.value) <= 1e-6
                    );
                    return (
                      <button
                        key={`${milestone.name}-${milestone.value}-${index}`}
                        type="button"
                        onClick={() =>
                          updateParameter(milestone.name, milestone.value)
                        }
                        aria-pressed={isActive}
                        title={milestone.note || undefined}
                        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition ${
                          isActive
                            ? "viz-milestone-chip-active border-amber-400 bg-amber-100 text-amber-900 shadow-[0_0_0_3px_rgba(245,158,11,0.18)] dark:border-amber-400/70 dark:bg-amber-400/20 dark:text-amber-100"
                            : "border-amber-200 bg-white text-amber-800 hover:border-amber-400 hover:bg-amber-50 dark:border-amber-500/40 dark:bg-slate-900 dark:text-amber-200 dark:hover:bg-amber-500/10"
                        }`}
                      >
                        <span
                          className="h-1.5 w-1.5 rounded-full"
                          style={{
                            backgroundColor: milestone.color || "#f59e0b",
                          }}
                        />
                        {milestone.label ||
                          `${milestone.name} = ${formatNumber(milestone.value, 3)}`}
                      </button>
                    );
                  })}
                </div>
                {active.length > 0 ? (
                  <div
                    role="status"
                    className="viz-milestone-note rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 dark:border-amber-500/50 dark:bg-amber-500/10"
                  >
                    {active.map((milestone, index) => (
                      <p
                        key={`${milestone.name}-${milestone.value}-${index}`}
                        className="text-xs leading-relaxed"
                      >
                        <span className="font-semibold text-amber-800 dark:text-amber-200">
                          {milestone.label}:
                        </span>{" "}
                        <span className="text-amber-900/90 dark:text-amber-100/90">
                          {milestone.note}
                        </span>
                      </p>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        ) : null}

        <div ref={containerRef}>
          <Suspense
            fallback={
              <div
                className="flex items-center justify-center rounded-xl border border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-700 dark:bg-slate-900"
                style={{ height }}
              >
                <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Đang tải hình...
              </div>
            }
          >
            {spec.kind === "graph2d" ? (
              <Graph2DCanvas
                spec={spec}
                samples={renderedSamples}
                markers={markers}
                scope={values}
                highlightKinds={highlightKinds}
                height={height}
              />
            ) : spec.kind === "graph3d" || spec.kind === "geometry3d" ? (
              <Graph3DCanvas
                spec={spec}
                samples={renderedSamples}
                markers={markers}
                height={height}
                editable={spec.kind === "geometry3d" && editable}
                onGeometryCommit={
                  spec.kind === "geometry3d" ? onGeometryCommit : undefined
                }
                canUndo={canUndo}
                canRedo={canRedo}
                onUndo={onUndo}
                onRedo={onRedo}
                onReset={onReset}
              />
            ) : (
              <PlanarCanvas spec={spec} height={height} />
            )}
          </Suspense>
        </div>

        {(spec.kind === "graph2d" || spec.kind === "graph3d") && markers.length > 0 ? (
          <div className="flex flex-wrap gap-1.5" aria-label="Các điểm đáng chú ý">
            {markers.map((marker, index) => {
              const highlighted =
                Boolean(marker.highlight) ||
                !highlightKinds ||
                highlightKinds.size === 0 ||
                highlightKinds.has(marker.kind);
              return (
                <span
                  key={`${marker.kind}-${marker.x}-${marker.y}-${index}`}
                  title={marker.note || undefined}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                    marker.highlight
                      ? "border-amber-400 bg-amber-50 text-amber-900 dark:border-amber-400/70 dark:bg-amber-400/15 dark:text-amber-100"
                      : highlighted
                        ? "border-slate-200 bg-white text-slate-700 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-200"
                        : "border-slate-100 bg-slate-50 text-slate-400 opacity-70 dark:border-slate-800 dark:bg-slate-900/40 dark:text-slate-500"
                  }`}
                >
                  <span
                    className="h-2 w-2 rounded-full"
                    style={{ backgroundColor: marker.color || "#dc2626" }}
                  />
                  {markerSummary(marker)}
                </span>
              );
            })}
          </div>
        ) : null}

        {spec.analysis?.derivative ? (
          <p className="text-[11px] text-slate-500 dark:text-slate-400">
            Đạo hàm:{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-slate-700 dark:bg-slate-700 dark:text-slate-200">
              f'(x) = {String(spec.analysis.derivative)}
            </code>
          </p>
        ) : null}

        {!hideSave || storedId ? (
          <footer className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 dark:border-slate-700">
            {!storedId && !hideSave ? (
              <button
                type="button"
                onClick={() => void handleSave()}
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-lg bg-primary-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {saving ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
                {saving ? "Đang lưu..." : "Lưu hình"}
              </button>
            ) : null}

            {storedId ? (
              <>
                <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-600 dark:text-slate-300">
                  {visibility === "private" ? (
                    <EyeOff className="h-3.5 w-3.5" />
                  ) : (
                    <Eye className="h-3.5 w-3.5" />
                  )}
                  <span className="sr-only sm:not-sr-only">Chia sẻ:</span>
                  <select
                    value={visibility}
                    disabled={updatingVisibility || hideSave}
                    onChange={(event) =>
                      void handleVisibilityChange(event.target.value as VizVisibility)
                    }
                    aria-label="Quyền xem hình"
                    className="rounded-md border border-slate-200 bg-white px-2 py-1 text-[11px] text-slate-700 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-200"
                  >
                    <option value="private">Riêng tư</option>
                    <option value="unlisted">Ai có link</option>
                    <option value="public">Công khai</option>
                  </select>
                </label>
                <button
                  type="button"
                  onClick={() => void copyShareLink()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-primary-400 hover:text-primary-600 dark:border-slate-600 dark:text-slate-200"
                >
                  {copied ? (
                    <Check className="h-3.5 w-3.5 text-emerald-600" />
                  ) : (
                    <Copy className="h-3.5 w-3.5" />
                  )}
                  {copied ? "Đã chép link" : "Chép link chia sẻ"}
                </button>
                {hideSave ? null : (
                  <span className="text-[11px] text-slate-400">
                    Mặc định riêng tư — chỉ chia sẻ khi bạn chủ động đổi.
                  </span>
                )}
              </>
            ) : !hideSave ? (
              <span className="text-[11px] text-slate-400">
                Lưu để mở lại và chia sẻ bằng link.
              </span>
            ) : null}
          </footer>
        ) : null}
      </div>
    </section>
  );
}
