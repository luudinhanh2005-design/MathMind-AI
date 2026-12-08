import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Sigma, Loader2, Eye, EyeOff } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function ResetPassword() {
  const { baseUrl } = useAPI();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const initialToken = useMemo(() => params.get("token") || "", [params]);

  const [token, setToken] = useState(initialToken);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (password !== confirm) {
      setError("Mật khẩu nhập lại không khớp");
      return;
    }
    if (password.length < 6) {
      setError("Mật khẩu phải có ít nhất 6 ký tự");
      return;
    }
    setLoading(true);
    try {
      const api = getApiClient(baseUrl, null);
      await api.post("/api/auth/reset-password", { token, new_password: password });
      setDone(true);
      setTimeout(() => navigate("/login"), 2000);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Đặt lại mật khẩu thất bại");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-900 px-6 py-12">
      <div className="w-full max-w-md">
        <Link to="/" className="flex items-center justify-center gap-2 font-bold text-xl text-primary-600 mb-8">
          <Sigma className="w-6 h-6" /> MathMind AI
        </Link>
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-2">Đặt lại mật khẩu</h2>
        <p className="text-slate-500 dark:text-slate-400 mb-8">
          Nhập token đặt lại (từ email hoặc màn hình trước) và mật khẩu mới.
        </p>

        {done && (
          <div className="mb-4 p-3 rounded-lg bg-green-50 dark:bg-green-900/30 border border-green-200 dark:border-green-800 text-green-700 dark:text-green-300 text-sm">
            Đặt lại mật khẩu thành công. Đang chuyển tới trang đăng nhập...
          </div>
        )}
        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Token</label>
            <input
              className="input-base font-mono text-sm"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              required
              placeholder="Dán token đặt lại mật khẩu"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Mật khẩu mới</label>
            <div className="relative">
              <input
                className="input-base pr-12"
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={6}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                aria-label={showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
              >
                {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
              </button>
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Nhập lại mật khẩu</label>
            <input
              className="input-base"
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
              minLength={6}
            />
          </div>
          <button type="submit" disabled={loading || done} className="btn-primary w-full py-3">
            {loading ? <><Loader2 className="w-5 h-5 animate-spin" /> Đang xử lý...</> : "Đặt lại mật khẩu"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
          <Link to="/login" className="text-primary-600 dark:text-primary-400 font-medium hover:underline">
            Quay lại đăng nhập
          </Link>
        </p>
      </div>
    </div>
  );
}
