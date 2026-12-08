import { useState, useEffect, useMemo } from "react";
import { Link } from "react-router-dom";
import {
  Users, MessageSquare, Dumbbell, Sparkles, Shield, Search,
  ChevronLeft, ChevronRight, Trash2, UserCheck, UserX, ShieldCheck, ShieldOff,
  UserCog, Cpu, Activity, GraduationCap,
} from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Badge, Skeleton, EmptyState } from "../components/ui";
import { toast } from "../components/Toast";

const PAGE_SIZE = 10;

export default function AdminDashboard() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [stats, setStats] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const load = async () => {
      try {
        const [sRes, uRes, sessRes] = await Promise.all([
          api.get("/api/admin/stats"),
          api.get("/api/admin/users"),
          api.get("/api/admin/sessions"),
        ]);
        setStats(sRes.data);
        setUsers(uRes.data || []);
        setSessions(sessRes.data || []);
      } catch (err: any) {
        setError(err.response?.data?.detail || "Không tải được dữ liệu admin");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const filtered = useMemo(() => {
    const value = query.trim().toLowerCase();
    if (!value) return users;
    return users.filter((u) =>
      [u.email, u.username, u.full_name]
        .filter(Boolean)
        .some((field: string) => field.toLowerCase().includes(value))
    );
  }, [users, query]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageUsers = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const toggleActive = async (userId: number) => {
    try {
      await api.post(`/api/admin/users/${userId}/toggle-active`);
      setUsers(users.map((u) => (u.id === userId ? { ...u, is_active: !u.is_active } : u)));
      toast("Đã cập nhật trạng thái người dùng", "success");
    } catch {
      toast("Không cập nhật được trạng thái", "error");
    }
  };

  const toggleSuperuser = async (userId: number) => {
    try {
      await api.post(`/api/admin/users/${userId}/toggle-superuser`);
      setUsers(users.map((u) => (u.id === userId ? { ...u, is_superuser: !u.is_superuser } : u)));
      toast("Đã cập nhật quyền admin", "success");
    } catch {
      toast("Không cập nhật được quyền", "error");
    }
  };

  const deleteUser = async (userId: number) => {
    if (!confirm("Xóa người dùng này? Hành động không thể hoàn tác.")) return;
    try {
      await api.delete(`/api/admin/users/${userId}`);
      setUsers(users.filter((u) => u.id !== userId));
      toast("Đã xóa người dùng", "success");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không thể xóa", "error");
    }
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Quản trị hệ thống" subtitle="Đang tải dữ liệu..." />
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="card p-4 space-y-2">
              <Skeleton className="h-3 w-2/3" />
              <Skeleton className="h-7 w-1/2" />
            </div>
          ))}
        </div>
        <div className="card h-96 p-6">
          <Skeleton className="h-4 w-1/4 mb-4" />
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-11/12" />
          <Skeleton className="h-3 w-10/12" />
        </div>
      </div>
    );
  }

  const statCards = [
    { label: "Người dùng", value: stats?.total_users ?? 0, icon: Users, color: "text-indigo-600 dark:text-indigo-400" },
    { label: "Phiên chat", value: stats?.total_sessions ?? 0, icon: MessageSquare, color: "text-blue-600 dark:text-blue-400" },
    { label: "Tin nhắn", value: stats?.total_messages ?? 0, icon: Sparkles, color: "text-emerald-600 dark:text-emerald-400" },
    { label: "Luyện tập", value: stats?.total_practice ?? 0, icon: Dumbbell, color: "text-amber-600 dark:text-amber-400" },
    { label: "Tổng XP", value: stats?.total_xp ?? 0, icon: Shield, color: "text-purple-600 dark:text-purple-400" },
  ];

  const adminLinks = [
    { to: "/admin/users", label: "Người dùng & vai trò", description: "Gán role, khóa, cấp admin, xóa", icon: UserCog },
    { to: "/admin/classes", label: "Lớp học", description: "Toàn bộ lớp và số liệu", icon: GraduationCap },
    { to: "/admin/ai", label: "Cấu hình AI", description: "Model, cloud, RAG, LangGraph", icon: Cpu },
    { to: "/admin/monitoring", label: "Giám sát", description: "Hardware, DB, uptime", icon: Activity },
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <PageHeader
        title="Quản trị hệ thống"
        subtitle="Quản lý người dùng, lớp học, cấu hình AI và giám sát vận hành"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {adminLinks.map((item) => (
          <Link key={item.to} to={item.to}>
            <Card hover className="p-4 h-full flex items-start gap-3">
              <div className="p-2 rounded-lg bg-primary-50 dark:bg-primary-900/30 text-primary-600 dark:text-primary-400">
                <item.icon className="w-5 h-5" />
              </div>
              <div>
                <p className="font-semibold text-slate-800 dark:text-slate-100 text-sm">{item.label}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{item.description}</p>
              </div>
            </Card>
          </Link>
        ))}
      </div>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {statCards.map((s) => (
          <Card key={s.label} className="p-4">
            <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400 text-xs mb-1.5">
              <s.icon className="w-4 h-4" /> {s.label}
            </div>
            <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Users table */}
        <Card className="lg:col-span-2 overflow-hidden">
          <div className="p-4 border-b border-slate-200 dark:border-slate-700 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100">
              Người dùng <span className="text-slate-400 font-normal">({filtered.length})</span>
            </h3>
            <div className="relative w-full sm:w-64">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
              <input
                value={query}
                onChange={(e) => { setQuery(e.target.value); setPage(1); }}
                placeholder="Tìm email / username..."
                className="input-base pl-9 text-sm h-10"
                aria-label="Tìm người dùng"
              />
            </div>
          </div>

          {pageUsers.length === 0 ? (
            <EmptyState
              icon={<Users className="w-10 h-10" />}
              title={query ? "Không tìm thấy người dùng" : "Chưa có người dùng"}
              description={query ? `Không có kết quả cho "${query}"` : "Khi có người đăng ký, họ sẽ xuất hiện ở đây."}
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-700">
                  <thead className="bg-slate-50 dark:bg-slate-800/50">
                    <tr>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">ID</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">Email / Username</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">Quyền</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">Trạng thái</th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-700">
                    {pageUsers.map((u) => (
                      <tr key={u.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="px-4 py-3 text-sm text-slate-700 dark:text-slate-300">{u.id}</td>
                        <td className="px-4 py-3 text-sm">
                          <div className="font-medium text-slate-800 dark:text-slate-100">{u.email}</div>
                          <div className="text-xs text-slate-500">{u.username}</div>
                        </td>
                        <td className="px-4 py-3">
                          <button
                            onClick={() => toggleSuperuser(u.id)}
                            className={`inline-flex items-center gap-1 px-2 py-1 text-xs rounded-full border transition ${
                              u.is_superuser
                                ? "bg-purple-50 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800"
                                : "bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-700"
                            }`}
                            title={u.is_superuser ? "Bỏ quyền admin" : "Cấp quyền admin"}
                          >
                            {u.is_superuser ? <ShieldCheck className="w-3 h-3" /> : <ShieldOff className="w-3 h-3" />}
                            {u.is_superuser ? "Admin" : "User"}
                          </button>
                        </td>
                        <td className="px-4 py-3">
                          <button
                            onClick={() => toggleActive(u.id)}
                            className={`inline-flex items-center gap-1 px-2 py-1 text-xs rounded-full border transition ${
                              u.is_active
                                ? "bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-300 border-green-200 dark:border-green-800"
                                : "bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-300 border-red-200 dark:border-red-800"
                            }`}
                          >
                            {u.is_active ? <UserCheck className="w-3 h-3" /> : <UserX className="w-3 h-3" />}
                            {u.is_active ? "Active" : "Banned"}
                          </button>
                        </td>
                        <td className="px-4 py-3">
                          {!u.is_superuser && (
                            <button
                              onClick={() => deleteUser(u.id)}
                              className="p-1.5 text-slate-400 hover:text-red-600 transition"
                              title="Xóa người dùng"
                              aria-label="Xóa người dùng"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              <div className="p-3 border-t border-slate-200 dark:border-slate-700 flex items-center justify-between text-sm">
                <span className="text-slate-500 dark:text-slate-400 text-xs">
                  Hiển thị {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filtered.length)} / {filtered.length}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setPage(page - 1)}
                    disabled={safePage <= 1}
                    className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 transition"
                    aria-label="Trang trước"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <span className="text-xs text-slate-600 dark:text-slate-300 min-w-[3rem] text-center">
                    {safePage} / {totalPages}
                  </span>
                  <button
                    onClick={() => setPage(page + 1)}
                    disabled={safePage >= totalPages}
                    className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 transition"
                    aria-label="Trang sau"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </>
          )}
        </Card>

        {/* Sessions */}
        <Card>
          <div className="p-4 border-b border-slate-200 dark:border-slate-700">
            <h3 className="font-semibold text-slate-800 dark:text-slate-100">Phiên chat gần đây</h3>
          </div>
          <div className="max-h-[560px] overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
            {sessions.slice(0, 10).map((s) => (
              <div key={s.id} className="p-4">
                <p className="text-xs text-slate-500">
                  User #{s.user_id} · <Badge variant="default">#{s.id}</Badge>
                </p>
                <p className="text-sm text-slate-800 dark:text-slate-100 mt-1 line-clamp-2">{s.title}</p>
                <p className="text-xs text-slate-400 mt-1">
                  {new Date(s.created_at).toLocaleString("vi-VN")}
                </p>
              </div>
            ))}
            {sessions.length === 0 && (
              <p className="p-6 text-center text-sm text-slate-500">Chưa có phiên chat nào.</p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
