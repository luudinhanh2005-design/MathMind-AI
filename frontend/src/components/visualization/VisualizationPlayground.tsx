import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2, Play, Sparkles } from "lucide-react";
import { useAPI } from "../../context/APIContext";
import { VisualizationCard } from "./VisualizationCard";
import { fetchFromExpression } from "../../lib/visualizationApi";
import type {
  VizExpressionKind,
  VizInequality,
  VisualizationRenderResult,
} from "../../types/visualization";

interface Preset {
  id: string;
  label: string;
  kind: VizExpressionKind;
  expression: string;
  x_expression?: string;
  y_expression?: string;
  inequality?: VizInequality;
  title: string;
  parameters?: Record<string, number>;
}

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
];

const KIND_LABELS: Record<VizExpressionKind, string> = {
  explicit: "Hàm số y = f(x)",
  parametric: "Tham số (x(t), y(t))",
  polar: "Cực r = f(θ)",
  inequality: "Bất phương trình y … f(x)",
  implicit: "Ẩn f(x, y) = 0",
};

/**
 * Playground dành cho học sinh: nhập biểu thức → backend SymPy dựng
 * VisualizationSpec v1 → thẻ tương tác với thanh trượt tham số.
 */
export function VisualizationPlayground() {
  const { baseUrl, token } = useAPI();
  const [presetId, setPresetId] = useState<string>(PRESETS[0].id);
  const [kind, setKind] = useState<VizExpressionKind>(PRESETS[0].kind);
  const [expression, setExpression] = useState(PRESETS[0].expression);
  const [xExpression, setXExpression] = useState("cos(t)");
  const [yExpression, setYExpression] = useState("sin(t)");
  const [inequality, setInequality] = useState<VizInequality>(">=");
  const [title, setTitle] = useState(PRESETS[0].title);
  const [parameters, setParameters] = useState<Record<string, number>>(
    PRESETS[0].parameters ?? {}
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<VisualizationRenderResult | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const run = useCallback(
    async (config: {
      kind: VizExpressionKind;
      expression: string;
      x_expression: string;
      y_expression: string;
      inequality: VizInequality;
      title: string;
      parameters: Record<string, number>;
    }) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      setLoading(true);
      setError("");
      try {
        const payload = await fetchFromExpression(
          { baseUrl, token, signal: controller.signal },
          {
            expression: config.expression,
            kind: config.kind,
            x_expression: config.x_expression,
            y_expression: config.y_expression,
            inequality: config.inequality,
            title: config.title,
            parameters: config.parameters,
          }
        );
        setResult(payload);
      } catch (err) {
        if ((err as { name?: string })?.name === "AbortError") return;
        setResult(null);
        setError(
          err instanceof Error
            ? err.message
            : "Chưa dựng được hình. Hãy kiểm tra biểu thức và thử lại."
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    },
    [baseUrl, token]
  );

  useEffect(() => {
    void run({
      kind: PRESETS[0].kind,
      expression: PRESETS[0].expression,
      x_expression: "cos(t)",
      y_expression: "sin(t)",
      inequality: ">=",
      title: PRESETS[0].title,
      parameters: PRESETS[0].parameters ?? {},
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyPreset = (preset: Preset) => {
    setPresetId(preset.id);
    setKind(preset.kind);
    setExpression(preset.expression);
    setXExpression(preset.x_expression ?? "cos(t)");
    setYExpression(preset.y_expression ?? "sin(t)");
    setInequality(preset.inequality ?? ">=");
    setTitle(preset.title);
    setParameters(preset.parameters ?? {});
    void run({
      kind: preset.kind,
      expression: preset.expression,
      x_expression: preset.x_expression ?? "cos(t)",
      y_expression: preset.y_expression ?? "sin(t)",
      inequality: preset.inequality ?? ">=",
      title: preset.title,
      parameters: preset.parameters ?? {},
    });
  };

  const submit = () => {
    void run({
      kind,
      expression,
      x_expression: xExpression,
      y_expression: yExpression,
      inequality,
      title: title.trim(),
      parameters,
    });
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[360px_minmax(0,1fr)]">
      <section className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
          <Sparkles className="h-4 w-4 text-primary-600" />
          Khám phá hình toán học
        </h2>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Nhập biểu thức, hệ thống tính hình bằng SymPy rồi cho bạn kéo tham số,
          xem nghiệm và đỉnh thay đổi.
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
              value={kind}
              onChange={(event) => setKind(event.target.value as VizExpressionKind)}
              className="input-base mt-1 w-full text-sm"
            >
              {Object.entries(KIND_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>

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
            </>
          ) : (
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
              {kind === "implicit" ? "Phương trình f(x, y) = 0" : "Biểu thức"}
              <textarea
                value={expression}
                onChange={(event) => setExpression(event.target.value)}
                rows={2}
                className="input-base mt-1 w-full font-mono text-sm"
                placeholder="x^2 - 2*x - 3"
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
            onClick={submit}
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-primary-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-primary-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Play className="h-4 w-4" />
            )}
            {loading ? "Đang dựng hình..." : "Vẽ hình tương tác"}
          </button>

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
