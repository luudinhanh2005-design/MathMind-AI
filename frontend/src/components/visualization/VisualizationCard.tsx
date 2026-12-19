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
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { useAPI } from "../../context/APIContext";
import { toast } from "../Toast";
import { downloadPng, downloadSvg } from "../../lib/exportSvg";
import {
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
  saveVisualization,
  updateVisualization,
} from "../../lib/visualizationApi";
import type {
  SavedVisualization,
  VisualizationSpec,
  VizSegments,
  VizVisibility,
} from "../../types/visualization";

const Graph2DCanvas = lazy(() => import("./Graph2DCanvas"));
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

  // Đổi spec (ví dụ chọn ví dụ khác trong Studio) thì nạp lại tham số.
  useEffect(() => {
    setValues(parameterScope(spec, initialParameters));
  }, [spec]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setStoredId(savedId);
  }, [savedId]);

  const evaluation = useMemo<LocalEvaluationResult>(() => {
    if (spec.kind !== "graph2d") {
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
  }, [evaluation.samples, initialSamples, pristine, spec.expressions]);

  const markers = useMemo(() => {
    if (spec.kind !== "graph2d") return spec.markers ?? [];
    const sourceMarkers =
      evaluation.markers.length > 0 ? evaluation.markers : spec.markers ?? [];
    const visible = visibleMarkers(sourceMarkers, spec.viewport);
    return visible.slice(0, 24);
  }, [evaluation.markers, spec.kind, spec.markers, spec.viewport]);

  const hasParameters = (spec.parameters?.length ?? 0) > 0;
  const isVerified =
    spec.analysis?.verified_by === "sympy" || (spec.markers?.length ?? 0) > 0;

  const updateParameter = useCallback(
    (name: string, rawValue: number) => {
      const parameter = spec.parameters.find((item) => item.name === name);
      if (!parameter) return;
      const next = clampParameter(parameter, rawValue);
      setValues((current) => ({ ...current, [name]: next }));
    },
    [spec.parameters]
  );

  const resetParameters = useCallback(() => {
    setValues(parameterScope(spec));
  }, [spec]);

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
          {isVerified ? (
            <p className="mt-0.5 text-[11px] text-emerald-600 dark:text-emerald-400">
              Đã kiểm chứng bằng SymPy · kéo tham số để khám phá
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
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                Khám phá tham số (what-if)
              </span>
              <button
                type="button"
                onClick={resetParameters}
                className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-500 hover:bg-slate-200 hover:text-slate-700 dark:text-slate-400 dark:hover:bg-slate-800"
              >
                <RotateCcw className="h-3 w-3" /> Đặt lại
              </button>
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
            ) : (
              <PlanarCanvas spec={spec} height={height} />
            )}
          </Suspense>
        </div>

        {spec.kind === "graph2d" && markers.length > 0 ? (
          <div className="flex flex-wrap gap-1.5" aria-label="Các điểm đáng chú ý">
            {markers.map((marker, index) => {
              const highlighted =
                !highlightKinds ||
                highlightKinds.size === 0 ||
                highlightKinds.has(marker.kind);
              return (
                <span
                  key={`${marker.kind}-${marker.x}-${marker.y}-${index}`}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                    highlighted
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
