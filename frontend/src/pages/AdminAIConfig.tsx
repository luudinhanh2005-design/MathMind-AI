import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Cpu, Play, RefreshCw, Save, Square, Server, Zap } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Badge, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

interface FormState {
  ai_mode: string;
  cloud_fallback_enabled: boolean;
  cloud_fallback_require_confirmation: boolean;
  cloud_fallback_on_low_confidence: boolean;
  cloud_fallback_on_verification_failure: boolean;
  cloud_fallback_on_local_server_error: boolean;
  rag_bm25_enabled: boolean;
  rag_reranker_enabled: boolean;
  rag_top_k: number;
  langgraph_enabled: boolean;
  orchestrator_enabled: boolean;
  local_context_size: number;
  local_max_tokens: number;
  local_max_concurrency: number;
}

const DEFAULT_FORM: FormState = {
  ai_mode: "local_first",
  cloud_fallback_enabled: false,
  cloud_fallback_require_confirmation: true,
  cloud_fallback_on_low_confidence: true,
  cloud_fallback_on_verification_failure: true,
  cloud_fallback_on_local_server_error: false,
  rag_bm25_enabled: true,
  rag_reranker_enabled: false,
  rag_top_k: 5,
  langgraph_enabled: true,
  orchestrator_enabled: true,
  local_context_size: 8192,
  local_max_tokens: 4096,
  local_max_concurrency: 1,
};

export default function AdminAIConfig() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [form, setForm] = useState<FormState>(DEFAULT_FORM);
  const [status, setStatus] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadAll = async () => {
    try {
      const [settingsRes, statusRes] = await Promise.all([
        api.get("/api/ai/settings"),
        api.get("/api/ai/model/status"),
      ]);
      const s = settingsRes.data;
      setStatus(statusRes.data);
      setForm({
        ai_mode: s.ai_mode,
        cloud_fallback_enabled: Boolean(s.cloud_fallback_flag ?? s.cloud_fallback_enabled),
        cloud_fallback_require_confirmation: Boolean(s.cloud_fallback_require_confirmation),
        cloud_fallback_on_low_confidence: Boolean(s.cloud_fallback_on_low_confidence),
        cloud_fallback_on_verification_failure: Boolean(s.cloud_fallback_on_verification_failure),
        cloud_fallback_on_local_server_error: Boolean(s.cloud_fallback_on_local_server_error),
        rag_bm25_enabled: Boolean(s.rag_bm25_enabled),
        rag_reranker_enabled: Boolean(s.rag_reranker_enabled),
        rag_top_k: Number(s.rag_top_k ?? 5),
        langgraph_enabled: Boolean(s.langgraph_enabled),
        orchestrator_enabled: Boolean(s.orchestrator_enabled),
        local_context_size: Number(s.local_context_size ?? 8192),
        local_max_tokens: Number(s.local_max_tokens ?? 4096),
        local_max_concurrency: Number(s.local_max_concurrency ?? 1),
      });
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tải được cấu hình AI", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const update = <K extends keyof FormState>(key: K, value: FormState[K]) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  const save = async () => {
    setSaving(true);
    try {
      await api.put("/api/ai/settings", form);
      toast("Đã lưu cấu hình AI", "success");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không lưu được cấu hình", "error");
    } finally {
      setSaving(false);
    }
  };

  const modelAction = async (action: "start" | "stop") => {
    setBusy(true);
    try {
      await api.post(`/api/ai/model/${action}`, {});
      toast(action === "start" ? "Đang khởi động model local..." : "Đã dừng model local", "success");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Thao tác model thất bại", "error");
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Cấu hình AI" subtitle="Đang tải..." />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const hardware = status?.hardware || {};
  const runtime = status?.runtime || {};
  const device = runtime.device || hardware.selected_device || "unknown";
  const isLocalOnly = form.ai_mode === "local_only";

  const Toggle = ({ label, checked, onChange, hint }: { label: string; checked: boolean; onChange: (v: boolean) => void; hint?: string }) => (
    <label className="flex items-start gap-3 p-3 rounded-lg border border-slate-200 dark:border-slate-700 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/40">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 w-4 h-4" />
      <span>
        <span className="block text-sm font-medium text-slate-800 dark:text-slate-100">{label}</span>
        {hint && <span className="block text-xs text-slate-500 dark:text-slate-400 mt-0.5">{hint}</span>}
      </span>
    </label>
  );

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/admin">
            <Button variant="secondary" size="sm">
              <ArrowLeft className="w-4 h-4" /> Quản trị
            </Button>
          </Link>
        </div>
        <Button variant="secondary" size="sm" onClick={loadAll}>
          <RefreshCw className="w-4 h-4" /> Làm mới
        </Button>
      </div>

      <PageHeader
        title="Cấu hình AI"
        subtitle="Model local Qwen3-4B là chính; cloud chỉ dùng khi chính sách cho phép"
      />

      {isLocalOnly && (
        <div className="p-4 rounded-lg bg-amber-50 dark:bg-amber-900/30 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-sm">
          Chế độ <b>local_only</b> đang bật: mọi request chỉ chạy trên model local. Cloud fallback bị khóa.
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2 p-6 space-y-5">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Zap className="w-5 h-5" /> Chính sách chạy
          </h2>

          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">AI mode</label>
              <select
                value={form.ai_mode}
                onChange={(e) => update("ai_mode", e.target.value)}
                className="input-base"
              >
                <option value="cloud_first">cloud_first — Groq → Gemini → local (khuyến nghị)</option>
                <option value="local_first">local_first — local trước, cloud khi cần</option>
                <option value="local_only">local_only — chỉ local, cấm cloud</option>
                <option value="cloud_fallback_disabled">cloud_fallback_disabled — local, không fallback</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">RAG top_k</label>
              <Input
                type="number"
                min={1}
                max={50}
                value={form.rag_top_k}
                onChange={(e) => update("rag_top_k", Number(e.target.value))}
              />
            </div>
          </div>

          <div className="grid md:grid-cols-2 gap-3">
            <Toggle
              label="Bật cloud fallback"
              checked={form.cloud_fallback_enabled && !isLocalOnly}
              onChange={(v) => update("cloud_fallback_enabled", v)}
              hint={isLocalOnly ? "Bị khóa bởi local_only" : "Chỉ gọi cloud khi local không đạt"}
            />
            <Toggle
              label="Yêu cầu người dùng xác nhận"
              checked={form.cloud_fallback_require_confirmation}
              onChange={(v) => update("cloud_fallback_require_confirmation", v)}
              hint="Hỏi trước khi gửi dữ liệu lên cloud"
            />
            <Toggle
              label="Fallback khi độ tin cậy thấp"
              checked={form.cloud_fallback_on_low_confidence}
              onChange={(v) => update("cloud_fallback_on_low_confidence", v)}
            />
            <Toggle
              label="Fallback khi kiểm chứng thất bại"
              checked={form.cloud_fallback_on_verification_failure}
              onChange={(v) => update("cloud_fallback_on_verification_failure", v)}
            />
            <Toggle
              label="Fallback khi local server lỗi"
              checked={form.cloud_fallback_on_local_server_error}
              onChange={(v) => update("cloud_fallback_on_local_server_error", v)}
              hint="Mặc định tắt để lỗi local không âm thầm gọi cloud"
            />
            <Toggle
              label="BM25 trong hybrid RAG"
              checked={form.rag_bm25_enabled}
              onChange={(v) => update("rag_bm25_enabled", v)}
            />
            <Toggle
              label="Reranker"
              checked={form.rag_reranker_enabled}
              onChange={(v) => update("rag_reranker_enabled", v)}
              hint="Chỉ bật sau khi benchmark"
            />
            <Toggle
              label="LangGraph orchestration"
              checked={form.langgraph_enabled}
              onChange={(v) => update("langgraph_enabled", v)}
            />
            <Toggle
              label="V2 orchestrator"
              checked={form.orchestrator_enabled}
              onChange={(v) => update("orchestrator_enabled", v)}
            />
          </div>

          <div className="grid md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Context size</label>
              <Input type="number" min={512} step={512} value={form.local_context_size} onChange={(e) => update("local_context_size", Number(e.target.value))} />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Max tokens</label>
              <Input type="number" min={64} step={64} value={form.local_max_tokens} onChange={(e) => update("local_max_tokens", Number(e.target.value))} />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Max concurrency</label>
              <Input type="number" min={1} max={32} value={form.local_max_concurrency} onChange={(e) => update("local_max_concurrency", Number(e.target.value))} />
            </div>
          </div>

          <div className="flex justify-end">
            <Button onClick={save} isLoading={saving}>
              <Save className="w-4 h-4" /> Lưu cấu hình
            </Button>
          </div>
        </Card>

        <div className="space-y-6">
          <Card className="p-6 space-y-3">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Server className="w-5 h-5" /> Model local
            </h2>
            <div className="space-y-1.5 text-sm">
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Trạng thái</span>
                <Badge variant={status?.server_running ? "success" : "error"}>
                  {status?.server_running ? "Đang chạy" : "Đã dừng"}
                </Badge>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Thiết bị</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{device}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">GPU layers</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{runtime.gpu_layers ?? hardware.gpu_layers ?? "—"}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Kích thước</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{status?.model_size_gb ?? 0} GB</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Loại model</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{status?.model_kind ?? "—"}</span>
              </div>
            </div>
            <p className="text-xs text-slate-500 break-all">{status?.model_file || "Chưa cấu hình đường dẫn model"}</p>
            <div className="flex gap-2">
              <Button size="sm" onClick={() => modelAction("start")} disabled={busy || status?.server_running} isLoading={busy}>
                <Play className="w-4 h-4" /> Khởi động
              </Button>
              <Button size="sm" variant="danger" onClick={() => modelAction("stop")} disabled={busy || !status?.server_running}>
                <Square className="w-4 h-4" /> Dừng
              </Button>
            </div>
            {status?.last_error && (
              <p className="text-xs text-red-600 dark:text-red-400 break-words">Lỗi gần nhất: {status.last_error}</p>
            )}
          </Card>

          <Card className="p-6 space-y-3">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Cpu className="w-5 h-5" /> Hardware
            </h2>
            <div className="space-y-1.5 text-sm">
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">CPU</span>
                <span className="font-medium text-right text-slate-800 dark:text-slate-100">{hardware.cpu_logical_cores ?? "—"} luồng / {hardware.cpu_physical_cores ?? "—"} nhân</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">RAM</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{hardware.ram_total_gb ?? "—"} GB</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">GPU</span>
                <span className="font-medium text-right text-slate-800 dark:text-slate-100">{hardware.gpu_name || "Không có"}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">VRAM trống</span>
                <span className="font-medium text-slate-800 dark:text-slate-100">{hardware.vram_free_mb ?? "—"} MB</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">CUDA backend</span>
                <Badge variant={hardware.cuda_backend_available ? "success" : "warning"}>
                  {hardware.cuda_backend_available ? "Có" : "Không"}
                </Badge>
              </div>
            </div>
            <p className="text-xs text-slate-500">{hardware.reason || "Thiết bị được chọn tự động khi khởi động model."}</p>
          </Card>
        </div>
      </div>
    </div>
  );
}
