import { useState, useEffect } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function AdminDashboard() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [stats, setStats] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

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

  const toggleActive = async (userId: number) => {
    try {
      await api.post(`/api/admin/users/${userId}/toggle-active`);
      setUsers(users.map((u) => (u.id === userId ? { ...u, is_active: !u.is_active } : u)));
    } catch (err) {
      alert("Lỗi");
    }
  };

  const toggleSuperuser = async (userId: number) => {
    try {
      await api.post(`/api/admin/users/${userId}/toggle-superuser`);
      setUsers(users.map((u) => (u.id === userId ? { ...u, is_superuser: !u.is_superuser } : u)));
    } catch (err) {
      alert("Lỗi");
    }
  };

  const deleteUser = async (userId: number) => {
    if (!confirm("Xóa user này?")) return;
    try {
      await api.delete(`/api/admin/users/${userId}`);
      setUsers(users.filter((u) => u.id !== userId));
    } catch (err: any) {
      alert(err.response?.data?.detail || "Không thể xóa");
    }
  };

  if (loading) return <div className="py-10 text-center text-gray-500">Đang tải...</div>;

  return (
    <div className="max-w-7xl mx-auto py-6">
      <h2 className="text-2xl font-bold text-gray-900 mb-6">Admin Dashboard</h2>
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded mb-6">
          {error}
        </div>
      )}

      {/* Stats cards */}
      {stats && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-8">
          {[
            { label: "Người dùng", value: stats.total_users, color: "text-indigo-600" },
            { label: "Phiên chat", value: stats.total_sessions, color: "text-blue-600" },
            { label: "Tin nhắn", value: stats.total_messages, color: "text-green-600" },
            { label: "Bài luyện tập", value: stats.total_practice, color: "text-amber-600" },
            { label: "Tổng XP", value: stats.total_xp, color: "text-purple-600" },
          ].map((s) => (
            <div key={s.label} className="bg-white p-4 rounded-lg shadow border border-gray-200">
              <p className="text-xs text-gray-500">{s.label}</p>
              <p className={`text-2xl font-bold ${s.color}`}>{s.value}</p>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Users table */}
        <div className="lg:col-span-2">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Quản lý người dùng</h3>
          <div className="bg-white rounded-lg shadow border border-gray-200 overflow-hidden">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">ID</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Email / Username</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Role</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Trạng thái</th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Hành động</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 text-sm text-gray-900">{u.id}</td>
                    <td className="px-4 py-3 text-sm">
                      <div className="font-medium text-gray-900">{u.email}</div>
                      <div className="text-gray-500">{u.username}</div>
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <button
                        onClick={() => toggleSuperuser(u.id)}
                        className={`px-2 py-1 text-xs rounded ${
                          u.is_superuser
                            ? "bg-purple-100 text-purple-700"
                            : "bg-gray-100 text-gray-600"
                        }`}
                      >
                        {u.is_superuser ? "Admin" : "User"}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <button
                        onClick={() => toggleActive(u.id)}
                        className={`px-2 py-1 text-xs rounded ${
                          u.is_active
                            ? "bg-green-100 text-green-700"
                            : "bg-red-100 text-red-700"
                        }`}
                      >
                        {u.is_active ? "Active" : "Banned"}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-sm">
                      {!u.is_superuser && (
                        <button
                          onClick={() => deleteUser(u.id)}
                          className="text-red-600 hover:text-red-800 text-xs"
                        >
                          Xóa
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Sessions list */}
        <div>
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Phiên chat gần đây</h3>
          <div className="bg-white rounded-lg shadow border border-gray-200 max-h-[600px] overflow-y-auto">
            <div className="divide-y divide-gray-100">
              {sessions.slice(0, 10).map((s) => (
                <div key={s.id} className="p-4">
                  <p className="text-xs text-gray-500">User #{s.user_id}</p>
                  <p className="text-sm text-gray-900 mt-1">{s.title}</p>
                  <p className="text-xs text-gray-400 mt-1">
                    {new Date(s.created_at).toLocaleString("vi-VN")}
                  </p>
                </div>
              ))}
              {sessions.length === 0 && (
                <div className="p-4 text-center text-gray-500 text-sm">
                  Chưa có phiên chat
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
