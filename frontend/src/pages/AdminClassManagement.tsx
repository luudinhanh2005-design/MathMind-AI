import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, GraduationCap, RefreshCw, Search, Trash2, Users } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Badge, EmptyState, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

interface AdminClass {
  id: number;
  name: string;
  grade: number;
  description: string | null;
  teacher_id: number;
  teacher_username: string | null;
  teacher_full_name: string | null;
  member_count: number;
  assignment_count: number;
  created_at: string;
}

export default function AdminClassManagement() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [classes, setClasses] = useState<AdminClass[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");

  const load = async () => {
    try {
      const res = await api.get("/api/admin/classes");
      setClasses(res.data || []);
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tải được danh sách lớp", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const filtered = useMemo(() => {
    const value = query.trim().toLowerCase();
    if (!value) return classes;
    return classes.filter((k) =>
      [k.name, k.teacher_username, k.teacher_full_name, String(k.grade)]
        .filter(Boolean)
        .some((field) => String(field).toLowerCase().includes(value))
    );
  }, [classes, query]);

  const remove = async (klass: AdminClass) => {
    if (!confirm(`Xóa lớp "${klass.name}"? Thành viên và bài tập của lớp cũng bị xóa.`)) return;
    try {
      await api.delete(`/api/admin/classes/${klass.id}`);
      setClasses((prev) => prev.filter((k) => k.id !== klass.id));
      toast("Đã xóa lớp", "success");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không xóa được lớp", "error");
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center justify-between gap-3">
        <Link to="/admin">
          <Button variant="secondary" size="sm">
            <ArrowLeft className="w-4 h-4" /> Quản trị
          </Button>
        </Link>
        <Button variant="secondary" size="sm" onClick={load}>
          <RefreshCw className="w-4 h-4" /> Làm mới
        </Button>
      </div>

      <PageHeader
        title="Quản lý lớp học"
        subtitle="Xem toàn bộ lớp do giáo viên tạo và số liệu thành viên/bài tập"
      />

      <Card className="p-4">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <Input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Tìm theo tên lớp, giáo viên, khối..."
            className="pl-9"
            aria-label="Tìm lớp"
          />
        </div>
      </Card>

      {loading ? (
        <Card className="p-6 space-y-3">
          <Skeleton className="h-4 w-1/4" />
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-2/3" />
        </Card>
      ) : filtered.length === 0 ? (
        <Card>
          <EmptyState
            icon={<GraduationCap className="w-12 h-12" />}
            title={query ? "Không tìm thấy lớp" : "Chưa có lớp nào"}
            description={query ? "Thử từ khóa khác." : "Khi giáo viên tạo lớp, lớp sẽ xuất hiện ở đây."}
          />
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-700">
              <thead className="bg-slate-50 dark:bg-slate-800/50">
                <tr>
                  {["ID", "Lớp", "Giáo viên", "Khối", "Thành viên", "Bài tập", "Ngày tạo", ""].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700">
                {filtered.map((k) => (
                  <tr key={k.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 text-sm text-slate-500">{k.id}</td>
                    <td className="px-4 py-3 text-sm">
                      <div className="font-medium text-slate-800 dark:text-slate-100">{k.name}</div>
                      <div className="text-xs text-slate-500 line-clamp-1">{k.description || "Không có mô tả"}</div>
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-700 dark:text-slate-300">
                      {k.teacher_username || `#${k.teacher_id}`}
                      {k.teacher_full_name ? <span className="text-xs text-slate-500"> · {k.teacher_full_name}</span> : null}
                    </td>
                    <td className="px-4 py-3"><Badge variant="info">Khối {k.grade}</Badge></td>
                    <td className="px-4 py-3 text-sm text-slate-700 dark:text-slate-300">
                      <span className="inline-flex items-center gap-1"><Users className="w-4 h-4" /> {k.member_count}</span>
                    </td>
                    <td className="px-4 py-3 text-sm text-slate-700 dark:text-slate-300">{k.assignment_count}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {k.created_at ? new Date(k.created_at).toLocaleDateString("vi-VN") : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => remove(k)}
                        className="p-1.5 text-slate-400 hover:text-red-600 transition"
                        title="Xóa lớp"
                        aria-label="Xóa lớp"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="p-3 border-t border-slate-200 dark:border-slate-700 text-xs text-slate-500">
            Tổng cộng {filtered.length} lớp
          </div>
        </Card>
      )}
    </div>
  );
}
