import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft, Search, Trash2, UserCheck, UserX, ShieldCheck, ShieldOff,
  ChevronLeft, ChevronRight, Users,
} from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Badge, EmptyState, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

const PAGE_SIZE = 15;
const ROLE_LABELS: Record<string, string> = {
  student: "Học sinh",
  teacher: "Giáo viên",
  parent: "Phụ huynh",
  admin: "Quản trị",
};

interface AdminUser {
  id: number;
  email: string;
  username: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
  role: string;
  created_at: string;
}

export default function AdminUserManagement() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [page, setPage] = useState(1);

  const loadUsers = async () => {
    try {
      const res = await api.get("/api/admin/users", { params: { skip: 0, limit: 1000 } });
      setUsers(res.data || []);
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tải được danh sách người dùng", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadUsers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const filtered = useMemo(() => {
    const value = query.trim().toLowerCase();
    return users.filter((u) => {
      const matchQuery =
        !value ||
        [u.email, u.username, u.full_name]
          .filter(Boolean)
          .some((field) => String(field).toLowerCase().includes(value));
      const matchRole = !roleFilter || u.role === roleFilter;
      return matchQuery && matchRole;
    });
  }, [users, query, roleFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageUsers = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const patchUser = (id: number, patch: Partial<AdminUser>) =>
    setUsers((prev) => prev.map((u) => (u.id === id ? { ...u, ...patch } : u)));

  const toggleActive = async (user: AdminUser) => {
    try {
      const res = await api.post(`/api/admin/users/${user.id}/toggle-active`);
      patchUser(user.id, { is_active: res.data.is_active });
      toast(res.data.is_active ? "Đã mở khóa tài khoản" : "Đã khóa tài khoản", "success");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không cập nhật được trạng thái", "error");
    }
  };

  const toggleSuperuser = async (user: AdminUser) => {
    const message = user.is_superuser
      ? `Bỏ quyền admin của ${user.username}?`
      : `Cấp quyền admin cho ${user.username}?`;
    if (!confirm(message)) return;
    try {
      const res = await api.post(`/api/admin/users/${user.id}/toggle-superuser`);
      patchUser(user.id, {
        is_superuser: res.data.is_superuser,
        role: res.data.is_superuser ? "admin" : user.role,
      });
      toast("Đã cập nhật quyền admin", "success");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không cập nhật được quyền", "error");
    }
  };

  const changeRole = async (user: AdminUser, role: string) => {
    if (role === user.role) return;
    try {
      const res = await api.post(`/api/admin/users/${user.id}/role`, { role });
      patchUser(user.id, { role: res.data.role });
      toast(`Đã đổi vai trò thành ${ROLE_LABELS[res.data.role] || res.data.role}`, "success");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không đổi được vai trò", "error");
    }
  };

  const deleteUser = async (user: AdminUser) => {
    if (!confirm(`Xóa người dùng ${user.username}? Hành động không thể hoàn tác.`)) return;
    try {
      await api.delete(`/api/admin/users/${user.id}`);
      setUsers((prev) => prev.filter((u) => u.id !== user.id));
      toast("Đã xóa người dùng", "success");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không thể xóa", "error");
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center gap-3">
        <Link to="/admin">
          <Button variant="secondary" size="sm">
            <ArrowLeft className="w-4 h-4" /> Quản trị
          </Button>
        </Link>
      </div>
      <PageHeader
        title="Quản lý người dùng"
        subtitle="Gán vai trò, khóa/mở tài khoản, cấp quyền admin và xóa người dùng"
      />

      <Card className="p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <Input
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
            placeholder="Tìm theo email, username, họ tên..."
            className="pl-9"
            aria-label="Tìm người dùng"
          />
        </div>
        <select
          value={roleFilter}
          onChange={(e) => {
            setRoleFilter(e.target.value);
            setPage(1);
          }}
          className="input-base sm:w-52"
          aria-label="Lọc theo vai trò"
        >
          <option value="">Tất cả vai trò</option>
          <option value="student">Học sinh</option>
          <option value="teacher">Giáo viên</option>
          <option value="parent">Phụ huynh</option>
          <option value="admin">Quản trị</option>
        </select>
      </Card>

      {loading ? (
        <Card className="p-6 space-y-3">
          <Skeleton className="h-4 w-1/4" />
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-3/4" />
        </Card>
      ) : pageUsers.length === 0 ? (
        <Card>
          <EmptyState
            icon={<Users className="w-12 h-12" />}
            title={query || roleFilter ? "Không tìm thấy người dùng" : "Chưa có người dùng"}
            description={query || roleFilter ? "Thử bộ lọc khác." : "Khi có người đăng ký, họ sẽ xuất hiện ở đây."}
          />
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 dark:divide-slate-700">
              <thead className="bg-slate-50 dark:bg-slate-800/50">
                <tr>
                  {["ID", "Người dùng", "Vai trò", "Trạng thái", "Quyền", "Thao tác"].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-700">
                {pageUsers.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3 text-sm text-slate-500">{u.id}</td>
                    <td className="px-4 py-3 text-sm">
                      <div className="font-medium text-slate-800 dark:text-slate-100">{u.email}</div>
                      <div className="text-xs text-slate-500">
                        {u.username}{u.full_name ? ` · ${u.full_name}` : ""}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={u.role}
                        onChange={(e) => changeRole(u, e.target.value)}
                        className="input-base py-1 text-xs"
                        aria-label={`Vai trò của ${u.username}`}
                      >
                        {Object.entries(ROLE_LABELS).map(([value, label]) => (
                          <option key={value} value={value}>{label}</option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => toggleActive(u)}
                        className={`inline-flex items-center gap-1 px-2 py-1 text-xs rounded-full border transition ${
                          u.is_active
                            ? "bg-green-50 dark:bg-green-900/30 text-green-700 dark:text-green-300 border-green-200 dark:border-green-800"
                            : "bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-300 border-red-200 dark:border-red-800"
                        }`}
                        title={u.is_active ? "Khóa tài khoản" : "Mở khóa tài khoản"}
                      >
                        {u.is_active ? <UserCheck className="w-3 h-3" /> : <UserX className="w-3 h-3" />}
                        {u.is_active ? "Hoạt động" : "Đã khóa"}
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => toggleSuperuser(u)}
                        className={`inline-flex items-center gap-1 px-2 py-1 text-xs rounded-full border transition ${
                          u.is_superuser
                            ? "bg-purple-50 dark:bg-purple-900/30 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800"
                            : "bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-700"
                        }`}
                        title={u.is_superuser ? "Bỏ quyền admin" : "Cấp quyền admin"}
                      >
                        {u.is_superuser ? <ShieldCheck className="w-3 h-3" /> : <ShieldOff className="w-3 h-3" />}
                        {u.is_superuser ? "Admin" : "Thường"}
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => deleteUser(u)}
                        disabled={u.is_superuser}
                        className="p-1.5 text-slate-400 hover:text-red-600 transition disabled:opacity-30 disabled:cursor-not-allowed"
                        title={u.is_superuser ? "Không thể xóa admin" : "Xóa người dùng"}
                        aria-label="Xóa người dùng"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
        </Card>
      )}

      {!loading && (
        <div className="flex flex-wrap gap-2 text-xs text-slate-500 dark:text-slate-400">
          <Badge variant="default">Tổng: {users.length}</Badge>
          {Object.entries(ROLE_LABELS).map(([role, label]) => (
            <Badge key={role} variant="info">
              {label}: {users.filter((u) => u.role === role).length}
            </Badge>
          ))}
        </div>
      )}
    </div>
  );
}
