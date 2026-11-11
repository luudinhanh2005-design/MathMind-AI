import { useCallback, useMemo, useRef, useState } from "react";
import { compile } from "mathjs";
import {
  Copy,
  Download,
  Eye,
  EyeOff,
  Plus,
  RotateCcw,
  Trash2,
  Sparkles,
  Table2,
  CircleDot,
} from "lucide-react";
import { Card, Button } from "../../ui";
import { GraphCanvas } from "./GraphCanvas";
import {
  GRAPH_STORAGE_KEY,
  GRAPH_COLORS,
  createEmptyExpression,
  defaultGraphDocument,
  type GraphDocument,
  type GraphExpression,
  type GraphKind,
  type InequalityOperator,
  type ViewportRange,
} from "../../../types/studio";
import { usePersistedState } from "../../../lib/studioStorage";
import {
  collectParameters,
  findExtrema,
  findIntersections,
  findRoots,
  formatNumber,
  integrate,
  makeFunction,
} from "../../../lib/graphing";
import { downloadPng, downloadSvg } from "../../../lib/exportSvg";
import { toast } from "../../Toast";

const INEQUALITY_LABEL: Record<InequalityOperator, string> = {
  ">": "y > f(x)",
  ">=": "y ≥ f(x)",
  "<": "y < f(x)",
  "<=": "y ≤ f(x)",
};

function tryCompile(expression: string): string | null {
  if (!expression.trim()) return "Biểu thức trống";
  try {
    compile(expression);
    return null;
  } catch (error) {
    return error instanceof Error ? error.message : "Biểu thức không hợp lệ";
  }
}

function expressionError(expr: GraphExpression): string | null {
  if (expr.kind === "parametric") {
    return tryCompile(expr.xExpression) ?? tryCompile(expr.yExpression);
  }
  return tryCompile(expr.expression);
}

const PRESETS: { id: string; label: string; build: () => GraphDocument }[] = [
  {
    id: "parabola",
    label: "Parabol",
    build: () => ({
      expressions: [
        {
          ...createEmptyExpression(`p-${Date.now()}`, GRAPH_COLORS[0]),
          kind: "explicit",
          expression: "x^2 - 2*x - 3",
        },
      ],
      parameters: {},
      settings: {
        ...defaultGraphDocument().settings,
        showDerivative: true,
        integralEnabled: false,
      },
    }),
  },
  {
    id: "trig",
    label: "Sin & Cos",
    build: () => ({
      expressions: [
        { ...createEmptyExpression(`s-${Date.now()}`, GRAPH_COLORS[0]), expression: "sin(x)" },
        { ...createEmptyExpression(`c-${Date.now()}`, GRAPH_COLORS[1]), expression: "cos(x)" },
      ],
      parameters: {},
      settings: { ...defaultGraphDocument().settings },
    }),
  },
  {
    id: "asymptotes",
    label: "Tiệm cận",
    build: () => ({
      expressions: [
        { ...createEmptyExpression(`t-${Date.now()}`, GRAPH_COLORS[0]), expression: "tan(x)" },
        { ...createEmptyExpression(`r-${Date.now()}`, GRAPH_COLORS[1]), expression: "1 / x" },
      ],
      parameters: {},
      settings: { ...defaultGraphDocument().settings },
    }),
  },
  {
    id: "circle",
    label: "Đường tròn",
    build: () => ({
      expressions: [
        {
          ...createEmptyExpression(`c-${Date.now()}`, GRAPH_COLORS[0]),
          kind: "parametric",
          xExpression: "3*cos(t)",
          yExpression: "3*sin(t)",
          tMin: 0,
          tMax: 6.2832,
        },
      ],
      parameters: {},
      settings: { ...defaultGraphDocument().settings },
    }),
  },
  {
    id: "rose",
    label: "Hoa hồng cực",
    build: () => ({
      expressions: [
        {
          ...createEmptyExpression(`r-${Date.now()}`, GRAPH_COLORS[4]),
          kind: "polar",
          expression: "3*sin(2*theta)",
          thetaMin: 0,
          thetaMax: 6.2832,
        },
      ],
      parameters: {},
      settings: { ...defaultGraphDocument().settings },
    }),
  },
  {
    id: "integral",
    label: "Tích phân",
    build: () => ({
      expressions: [
        { ...createEmptyExpression(`i-${Date.now()}`, GRAPH_COLORS[0]), expression: "x^2" },
      ],
      parameters: {},
      settings: {
        ...defaultGraphDocument().settings,
        integralEnabled: true,
        integralFrom: 0,
        integralTo: 2,
      },
    }),
  },
];

export function GraphTool() {
  const [graph, setGraph] = usePersistedState<GraphDocument>(
    GRAPH_STORAGE_KEY,
    defaultGraphDocument
  );
  const [selectedId, setSelectedId] = useState<string | null>(
    () => graph.expressions[0]?.id ?? null
  );
  const [compareId, setCompareId] = useState<string>("");
  const [range, setRange] = useState<ViewportRange>({ x: [-10, 10], y: [-8, 8] });
  const canvasRef = useRef<HTMLDivElement | null>(null);

  const parameters = useMemo(
    () => collectParameters(graph.expressions.flatMap((e) => [e.expression, e.xExpression, e.yExpression])),
    [graph.expressions]
  );

  const updateExpression = useCallback((id: string, patch: Partial<GraphExpression>) => {
    setGraph((current) => ({
      ...current,
      expressions: current.expressions.map((expr) =>
        expr.id === id ? { ...expr, ...patch } : expr
      ),
    }));
  }, [setGraph]);

  const updateSetting = useCallback(
    (patch: Partial<GraphDocument["settings"]>) => {
      setGraph((current) => ({
        ...current,
        settings: { ...current.settings, ...patch },
      }));
    },
    [setGraph]
  );

  const addExpression = () => {
    const id = `fn-${Date.now()}`;
    setGraph((current) => ({
      ...current,
      expressions: [
        ...current.expressions,
        createEmptyExpression(id, GRAPH_COLORS[current.expressions.length % GRAPH_COLORS.length]),
      ],
    }));
    setSelectedId(id);
  };

  const removeExpression = (id: string) => {
    setGraph((current) => ({
      ...current,
      expressions: current.expressions.filter((expr) => expr.id !== id),
    }));
  };

  const duplicateExpression = (expr: GraphExpression) => {
    const id = `fn-${Date.now()}`;
    setGraph((current) => {
      const index = current.expressions.findIndex((item) => item.id === expr.id);
      const clone = {
        ...expr,
        id,
        color: GRAPH_COLORS[(current.expressions.length + 1) % GRAPH_COLORS.length],
      };
      const expressions = [...current.expressions];
      expressions.splice(index + 1, 0, clone);
      return { ...current, expressions };
    });
    setSelectedId(id);
  };

  const applyPreset = (preset: (typeof PRESETS)[number]) => {
    const document = preset.build();
    setGraph(document);
    setSelectedId(document.expressions[0]?.id ?? null);
    toast(`Đã nạp mẫu “${preset.label}”`, "success");
  };

  const resetAll = () => {
    if (window.confirm("Xoá toàn bộ biểu thức và thiết lập?")) {
      const document = defaultGraphDocument();
      setGraph(document);
      setSelectedId(document.expressions[0]?.id ?? null);
    }
  };

  const exportPng = async () => {
    const ok = await downloadPng(canvasRef.current, "mathmind-do-thi");
    toast(ok ? "Đã tải ảnh PNG" : "Không xuất được ảnh PNG", ok ? "success" : "error");
  };

  const exportSvg = () => {
    const ok = downloadSvg(canvasRef.current, "mathmind-do-thi");
    toast(ok ? "Đã tải SVG" : "Không xuất được SVG", ok ? "success" : "error");
  };

  const errors = useMemo(
    () => new Map(graph.expressions.map((expr) => [expr.id, expressionError(expr)])),
    [graph.expressions]
  );

  const selected =
    graph.expressions.find((expr) => expr.id === selectedId) ??
    graph.expressions.find((expr) => expr.kind === "explicit") ??
    null;
  const selectedFn = useMemo(
    () =>
      selected && selected.kind === "explicit"
        ? makeFunction(selected.expression, graph.parameters, "x")
        : null,
    [selected, graph.parameters]
  );
  const compare = graph.expressions.find((expr) => expr.id === compareId);
  const compareFn = useMemo(
    () =>
      compare && compare.kind === "explicit"
        ? makeFunction(compare.expression, graph.parameters, "x")
        : null,
    [compare, graph.parameters]
  );

  const analysis = useMemo(() => {
    if (!selectedFn) return null;
    const [min, max] = range.x;
    return {
      roots: findRoots(selectedFn, min, max, 1000),
      intersections: compareFn ? findIntersections(selectedFn, compareFn, min, max, 1000) : [],
      extrema: findExtrema(selectedFn, min, max, 600),
      integral: integrate(selectedFn, graph.settings.integralFrom, graph.settings.integralTo, 400),
    };
  }, [selectedFn, compareFn, range.x, graph.settings.integralFrom, graph.settings.integralTo]);

  const tableRows = useMemo(() => {
    if (!selectedFn) return [];
    const [min, max] = range.x;
    const rows = [];
    for (let i = 0; i <= 6; i += 1) {
      const x = min + ((max - min) * i) / 6;
      rows.push({ x, y: selectedFn(x) });
    }
    return rows;
  }, [selectedFn, range.x]);

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
      {/* Bảng điều khiển */}
      <div className="space-y-4 xl:col-span-4">
        <Card className="p-4">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
              Biểu thức ({graph.expressions.length})
            </h3>
            <Button size="sm" onClick={addExpression}>
              <Plus className="h-4 w-4" /> Thêm
            </Button>
          </div>

          <div className="space-y-2">
            {graph.expressions.map((expr) => {
              const error = errors.get(expr.id);
              return (
                <div
                  key={expr.id}
                  className={`rounded-lg border p-2 transition ${
                    selectedId === expr.id
                      ? "border-primary-400 bg-primary-50/60 dark:border-primary-800 dark:bg-primary-900/20"
                      : "border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-800/60"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={expr.color}
                      onChange={(event) => updateExpression(expr.id, { color: event.target.value })}
                      className="h-8 w-8 cursor-pointer rounded border border-slate-200 bg-transparent p-0.5"
                      aria-label="Màu đồ thị"
                    />
                    <select
                      value={expr.kind}
                      onChange={(event) =>
                        updateExpression(expr.id, { kind: event.target.value as GraphKind })
                      }
                      className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                      aria-label="Loại biểu thức"
                    >
                      <option value="explicit">y = f(x)</option>
                      <option value="parametric">Tham số</option>
                      <option value="polar">Cực</option>
                      <option value="inequality">Bất phương trình</option>
                    </select>
                    <button
                      type="button"
                      onClick={() => updateExpression(expr.id, { visible: !expr.visible })}
                      className="rounded p-1.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-700"
                      aria-label={expr.visible ? "Ẩn" : "Hiện"}
                      title={expr.visible ? "Ẩn" : "Hiện"}
                    >
                      {expr.visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                    </button>
                    <button
                      type="button"
                      onClick={() => duplicateExpression(expr)}
                      className="rounded p-1.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-700"
                      aria-label="Nhân bản"
                      title="Nhân bản"
                    >
                      <Copy className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={() => removeExpression(expr.id)}
                      className="ml-auto rounded p-1.5 text-red-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-900/20"
                      aria-label="Xoá"
                      title="Xoá"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="mt-2 space-y-1.5">
                    {expr.kind === "parametric" ? (
                      <>
                        <input
                          value={expr.xExpression}
                          onChange={(event) => updateExpression(expr.id, { xExpression: event.target.value })}
                          className="input-base h-9 font-mono text-sm"
                          placeholder="x(t) = cos(t)"
                          aria-label="x(t)"
                        />
                        <input
                          value={expr.yExpression}
                          onChange={(event) => updateExpression(expr.id, { yExpression: event.target.value })}
                          className="input-base h-9 font-mono text-sm"
                          placeholder="y(t) = sin(t)"
                          aria-label="y(t)"
                        />
                        <div className="flex gap-2">
                          <label className="flex-1 text-[11px] text-slate-400">
                            t từ
                            <input
                              type="number"
                              value={expr.tMin}
                              onChange={(event) => updateExpression(expr.id, { tMin: Number(event.target.value) })}
                              className="input-base mt-0.5 h-8 px-2 text-xs"
                            />
                          </label>
                          <label className="flex-1 text-[11px] text-slate-400">
                            t đến
                            <input
                              type="number"
                              value={expr.tMax}
                              onChange={(event) => updateExpression(expr.id, { tMax: Number(event.target.value) })}
                              className="input-base mt-0.5 h-8 px-2 text-xs"
                            />
                          </label>
                        </div>
                      </>
                    ) : expr.kind === "polar" ? (
                      <>
                        <input
                          value={expr.expression}
                          onChange={(event) => updateExpression(expr.id, { expression: event.target.value })}
                          className="input-base h-9 font-mono text-sm"
                          placeholder="r(θ) = sin(2θ)"
                          aria-label="r(theta)"
                        />
                        <div className="flex gap-2">
                          <label className="flex-1 text-[11px] text-slate-400">
                            θ từ
                            <input
                              type="number"
                              value={expr.thetaMin}
                              onChange={(event) => updateExpression(expr.id, { thetaMin: Number(event.target.value) })}
                              className="input-base mt-0.5 h-8 px-2 text-xs"
                            />
                          </label>
                          <label className="flex-1 text-[11px] text-slate-400">
                            θ đến
                            <input
                              type="number"
                              value={expr.thetaMax}
                              onChange={(event) => updateExpression(expr.id, { thetaMax: Number(event.target.value) })}
                              className="input-base mt-0.5 h-8 px-2 text-xs"
                            />
                          </label>
                        </div>
                      </>
                    ) : (
                      <>
                        <input
                          value={expr.expression}
                          onChange={(event) => {
                            updateExpression(expr.id, { expression: event.target.value });
                            setSelectedId(expr.id);
                          }}
                          className="input-base h-9 font-mono text-sm"
                          placeholder="Ví dụ: sin(x), x^3 - 2x + 1"
                          aria-label="Biểu thức"
                        />
                        <div className="flex flex-wrap items-center gap-2">
                          {expr.kind === "inequality" && (
                            <select
                              value={expr.inequality}
                              onChange={(event) =>
                                updateExpression(expr.id, {
                                  inequality: event.target.value as InequalityOperator,
                                })
                              }
                              className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                              aria-label="Dấu so sánh"
                            >
                              {(Object.keys(INEQUALITY_LABEL) as InequalityOperator[]).map((op) => (
                                <option key={op} value={op}>
                                  {INEQUALITY_LABEL[op]}
                                </option>
                              ))}
                            </select>
                          )}
                          <label className="flex items-center gap-1 text-[11px] text-slate-400">
                            Miền x
                            <input
                              value={expr.domainMin}
                              onChange={(event) => updateExpression(expr.id, { domainMin: event.target.value })}
                              placeholder="-5"
                              className="h-7 w-14 rounded border border-slate-200 bg-transparent px-1.5 text-xs dark:border-slate-700"
                            />
                            →
                            <input
                              value={expr.domainMax}
                              onChange={(event) => updateExpression(expr.id, { domainMax: event.target.value })}
                              placeholder="5"
                              className="h-7 w-14 rounded border border-slate-200 bg-transparent px-1.5 text-xs dark:border-slate-700"
                            />
                          </label>
                        </div>
                      </>
                    )}
                    {error ? (
                      <p className="text-[11px] text-red-500">{error}</p>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setSelectedId(expr.id)}
                        className="text-[11px] text-primary-600 hover:underline dark:text-primary-300"
                      >
                        Chọn để phân tích
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>

          {graph.expressions.length === 0 && (
            <p className="py-6 text-center text-sm text-slate-400">
              Chưa có biểu thức. Bấm “Thêm” để bắt đầu.
            </p>
          )}
        </Card>

        {/* Tham số động */}
        {parameters.length > 0 && (
          <Card className="p-4">
            <div className="mb-2 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-primary-600" />
              <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Tham số</h3>
            </div>
            <div className="space-y-3">
              {parameters.map((name) => {
                const value = graph.parameters[name] ?? 1;
                return (
                  <label key={name} className="block">
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-600 dark:text-slate-300">{name} = {formatNumber(value, 2)}</span>
                      <input
                        type="number"
                        value={value}
                        onChange={(event) =>
                          setGraph((current) => ({
                            ...current,
                            parameters: { ...current.parameters, [name]: Number(event.target.value) },
                          }))
                        }
                        className="h-6 w-20 rounded border border-slate-200 bg-transparent px-1.5 text-xs dark:border-slate-700"
                      />
                    </div>
                    <input
                      type="range"
                      min={-5}
                      max={5}
                      step={0.1}
                      value={Math.max(-5, Math.min(5, value))}
                      onChange={(event) =>
                        setGraph((current) => ({
                          ...current,
                          parameters: { ...current.parameters, [name]: Number(event.target.value) },
                        }))
                      }
                      className="w-full accent-primary-600"
                    />
                  </label>
                );
              })}
            </div>
          </Card>
        )}

        {/* Ví dụ mẫu */}
        <Card className="p-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
            Ví dụ nhanh
          </h3>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => applyPreset(preset)}
                className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-600 transition hover:border-primary-400 hover:text-primary-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                {preset.label}
              </button>
            ))}
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
            <Button variant="secondary" size="sm" onClick={exportPng}>
              <Download className="h-4 w-4" /> PNG
            </Button>
            <Button variant="secondary" size="sm" onClick={exportSvg}>
              <Download className="h-4 w-4" /> SVG
            </Button>
            <button
              type="button"
              onClick={resetAll}
              className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
            >
              <RotateCcw className="h-4 w-4" /> Xoá bài
            </button>
          </div>
        </Card>
      </div>

      {/* Canvas + phân tích */}
      <div className="space-y-4 xl:col-span-8">
        <Card className="p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CircleDot className="h-4 w-4 text-primary-600" />
              <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Đồ thị</h3>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <label className="inline-flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={graph.settings.showGrid}
                  onChange={(event) => updateSetting({ showGrid: event.target.checked })}
                />
                Lưới
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={graph.settings.showAxes}
                  onChange={(event) => updateSetting({ showAxes: event.target.checked })}
                />
                Trục
              </label>
              <label className="inline-flex cursor-pointer items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={graph.settings.showDerivative}
                  onChange={(event) => updateSetting({ showDerivative: event.target.checked })}
                />
                Đạo hàm
              </label>
            </div>
          </div>

          <GraphCanvas
            expressions={graph.expressions}
            parameters={graph.parameters}
            settings={graph.settings}
            selectedId={selectedId}
            onRangeChange={setRange}
            canvasRef={canvasRef}
          />

          <p className="mt-2 text-xs text-slate-400">
            Kéo để di chuyển · lăn chuột hoặc pinch để phóng to · di chuột vào đồ thị để xem toạ độ.
          </p>
        </Card>

        {/* Phân tích */}
        {selectedFn && analysis && (
          <Card className="p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                Phân tích: <span className="font-mono text-primary-600 dark:text-primary-300">{selected?.expression}</span>
              </h3>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <label className="inline-flex items-center gap-1.5 text-slate-500">
                  So sánh với
                  <select
                    value={compareId}
                    onChange={(event) => setCompareId(event.target.value)}
                    className="rounded border border-slate-200 bg-transparent px-2 py-1 dark:border-slate-700"
                  >
                    <option value="">—</option>
                    {graph.expressions
                      .filter((expr) => expr.id !== selected?.id && expr.kind === "explicit")
                      .map((expr) => (
                        <option key={expr.id} value={expr.id}>
                          {expr.expression}
                        </option>
                      ))}
                  </select>
                </label>
                <label className="inline-flex items-center gap-1.5 text-slate-500">
                  <input
                    type="checkbox"
                    checked={graph.settings.integralEnabled}
                    onChange={(event) => updateSetting({ integralEnabled: event.target.checked })}
                  />
                  Tô tích phân
                </label>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div className="rounded-lg border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/50">
                <div className="text-[11px] uppercase tracking-wider text-slate-400">Nghiệm</div>
                <div className="mt-1 font-mono text-sm text-slate-800 dark:text-slate-100">
                  {analysis.roots.length
                    ? analysis.roots.slice(0, 6).map((root) => formatNumber(root)).join(", ")
                    : "—"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/50">
                <div className="text-[11px] uppercase tracking-wider text-slate-400">Giao điểm</div>
                <div className="mt-1 font-mono text-sm text-slate-800 dark:text-slate-100">
                  {analysis.intersections.length
                    ? analysis.intersections.slice(0, 6).map((root) => formatNumber(root)).join(", ")
                    : compareFn
                    ? "—"
                    : "Chọn hàm"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/50">
                <div className="text-[11px] uppercase tracking-wider text-slate-400">Cực trị</div>
                <div className="mt-1 font-mono text-xs text-slate-800 dark:text-slate-100">
                  {analysis.extrema.length
                    ? analysis.extrema.slice(0, 4).map((item) =>
                        `${item.type === "min" ? "↓" : "↑"} ${formatNumber(item.x, 3)}`
                      ).join("  ")
                    : "—"}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/50">
                <div className="text-[11px] uppercase tracking-wider text-slate-400">Tích phân</div>
                <div className="mt-1 flex items-center gap-2">
                  <input
                    type="number"
                    value={graph.settings.integralFrom}
                    onChange={(event) => updateSetting({ integralFrom: Number(event.target.value) })}
                    className="h-7 w-16 rounded border border-slate-200 bg-transparent px-1.5 text-xs dark:border-slate-700"
                    aria-label="Cận dưới"
                  />
                  <span className="text-slate-400">→</span>
                  <input
                    type="number"
                    value={graph.settings.integralTo}
                    onChange={(event) => updateSetting({ integralTo: Number(event.target.value) })}
                    className="h-7 w-16 rounded border border-slate-200 bg-transparent px-1.5 text-xs dark:border-slate-700"
                    aria-label="Cận trên"
                  />
                </div>
                <div className="mt-1 font-mono text-xs text-slate-800 dark:text-slate-100">
                  ≈ {analysis.integral === null ? "—" : formatNumber(analysis.integral)}
                </div>
              </div>
            </div>

            <div className="mt-3 overflow-x-auto">
              <div className="mb-1 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <Table2 className="h-3.5 w-3.5" /> Bảng giá trị
              </div>
              <table className="min-w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-400">
                    <th className="border-b border-slate-100 py-1.5 pr-4 dark:border-slate-800">x</th>
                    <th className="border-b border-slate-100 py-1.5 dark:border-slate-800">f(x)</th>
                  </tr>
                </thead>
                <tbody className="font-mono text-slate-700 dark:text-slate-200">
                  {tableRows.map((row) => (
                    <tr key={row.x}>
                      <td className="border-b border-slate-50 py-1 pr-4 dark:border-slate-800/60">{formatNumber(row.x)}</td>
                      <td className="border-b border-slate-50 py-1 dark:border-slate-800/60">
                        {row.y === null ? "—" : formatNumber(row.y)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}
