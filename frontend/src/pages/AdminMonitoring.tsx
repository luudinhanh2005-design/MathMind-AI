import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity, ArrowLeft, Cpu, Database, HardDrive, RefreshCw, Server,
} from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Badge, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

export default function AdminMonitoring() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [system, setSystem] = useState<any>(null);
  const [hardware, setHardware] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<string>("");

  const load = useCallback(async () => {
    try {
      const [sysRes, hwRes] = await Promise.all([
        api.get("/api/monitoring/system"),
        api.get("/api/monitoring/hardware"),
      ]);
      setSystem(sysRes.data);
      setHardware(hwRes.data);
      setLastUpdated(new Date().toLocaleTimeString("vi-VN"));
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tải được dữ liệu giám sát", "error");
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [load]);

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Giám sát hệ thống" subtitle="Đang tải..." />
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => <Skeleton key={i} className="h-28" />)}
        </div>
      </div>
    );
  }

  const dbCounts = system?.db_counts || {};
  const hw = hardware?.hardware || {};
  const runtime = hardware?.runtime || {};

  const cards = [
    { label: "Uptime", value: `${Math.round((system?.uptime_seconds ?? 0) / 60)} phút`, icon: Activity, color: "text-blue-600" },
    { label: "CPU", value: system?.cpu_percent != null ? `${system.cpu_percent}%` : "—", icon: Cpu, color: "text-indigo-600" },
    { label: "RAM tiến trình", value: system?.process_memory_mb != null ? `${system.process_memory_mb} MB` : "—", icon: Server, color: "text-emerald-600" },
    { label: "Đĩa trống", value: `${system?.disk?.free_gb ?? 0} GB`, icon: HardDrive, color: "text-amber-600" },
  ];

  const dbItems = [
    ["Người dùng", dbCounts.users],
    ["Phiên chat", dbCounts.chat_sessions],
    ["Tin nhắn", dbCounts.chat_messages],
    ["Lượt luyện tập", dbCounts.practice_attempts],
    ["Lớp học", dbCounts.teacher_classes],
    ["Bài tập", dbCounts.teacher_assignments],
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-3">
        <Link to="/admin">
          <Button variant="secondary" size="sm">
            <ArrowLeft className="w-4 h-4" /> Quản trị
          </Button>
        </Link>
        <div className="flex items-center gap-3">
          <span className="text-xs text-slate-500">Cập nhật: {lastUpdated || "—"}</span>
          <Button variant="secondary" size="sm" onClick={load}>
            <RefreshCw className="w-4 h-4" /> Làm mới
          </Button>
        </div>
      </div>

      <PageHeader
        title="Giám sát hệ thống"
        subtitle="Tự động làm mới mỗi 5 giây — số liệu lấy trực tiếp từ backend"
      />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {cards.map((card) => (
          <Card key={card.label} className="p-4">
            <div className="flex items-center gap-2 text-slate-500 text-xs mb-1.5">
              <card.icon className="w-4 h-4" /> {card.label}
            </div>
            <p className={`text-2xl font-bold ${card.color}`}>{card.value}</p>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-6 space-y-4">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Database className="w-5 h-5" /> Cơ sở dữ liệu
          </h2>
          <div className="grid grid-cols-2 gap-3">
            {dbItems.map(([label, value]) => (
              <div key={String(label)} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                <p className="text-xs text-slate-500">{label}</p>
                <p className="text-xl font-bold text-slate-800 dark:text-slate-100">{value ?? 0}</p>
              </div>
            ))}
          </div>
          <p className="text-xs text-slate-500">
            Python {system?.python} · {system?.platform}
          </p>
        </Card>

        <Card className="p-6 space-y-4">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Cpu className="w-5 h-5" /> Phần cứng & model
          </h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">Model server</span>
              <Badge variant={hardware?.server_running ? "success" : "error"}>
                {hardware?.server_running ? "Đang chạy" : "Đã dừng"}
              </Badge>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">Thiết bị inference</span>
              <span className="font-medium text-slate-800 dark:text-slate-100">{runtime.device || hw.selected_device || "—"}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">GPU layers</span>
              <span className="font-medium text-slate-800 dark:text-slate-100">{runtime.gpu_layers ?? hw.gpu_layers ?? "—"}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">GPU</span>
              <span className="font-medium text-right text-slate-800 dark:text-slate-100">{hw.gpu_name || "Không có"}</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">VRAM trống</span>
              <span className="font-medium text-slate-800 dark:text-slate-100">{hw.vram_free_mb ?? "—"} / {hw.vram_total_mb ?? "—"} MB</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">RAM hệ thống</span>
              <span className="font-medium text-slate-800 dark:text-slate-100">{hw.ram_available_gb ?? "—"} / {hw.ram_total_gb ?? "—"} GB</span>
            </div>
            <div className="flex justify-between gap-2">
              <span className="text-slate-500">CUDA backend</span>
              <Badge variant={hw.cuda_backend_available ? "success" : "warning"}>
                {hw.cuda_backend_available ? "Sẵn sàng" : "Không khả dụng"}
              </Badge>
            </div>
          </div>
          <p className="text-xs text-slate-500">{hw.reason || ""}</p>
        </Card>
      </div>

      <Card className="p-6">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white mb-3">Dung lượng đĩa</h2>
        <div className="h-3 w-full bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full ${((system?.disk?.used_percent ?? 0) > 90) ? "bg-red-500" : "bg-emerald-500"}`}
            style={{ width: `${Math.min(100, Math.max(0, system?.disk?.used_percent ?? 0))}%` }}
          />
        </div>
        <p className="text-xs text-slate-500 mt-2">
          Đã dùng {system?.disk?.used_percent ?? 0}% · còn trống {system?.disk?.free_gb ?? 0} GB / {system?.disk?.total_gb ?? 0} GB
        </p>
      </Card>
    </div>
  );
}
