import { useState } from "react";
import { Link } from "react-router-dom";
import { Sigma, Loader2, Mail } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function ForgotPassword() {
  const { baseUrl } = useAPI();
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [resetToken, setResetToken] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setMessage("");
    setResetToken("");
    try {
      const api = getApiClient(baseUrl, null);
      const res = await api.post("/api/auth/forgot-password", { email });
      setMessage(res.data?.message || "Đã tạo yêu cầu đặt lại mật khẩu.");
      if (res.data?.reset_token) setResetToken(res.data.reset_token);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không gửi được yêu cầu");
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
        <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-2">Quên mật khẩu</h2>
        <p className="text-slate-500 dark:text-slate-400 mb-8">
          Nhập email đã đăng ký để nhận liên kết đặt lại mật khẩu.
        </p>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">
            {error}
          </div>
        )}
        {message && (
          <div className="mb-4 p-3 rounded-lg bg-green-50 dark:bg-green-900/30 border border-green-200 dark:border-green-800 text-green-700 dark:text-green-300 text-sm">
            {message}
          </div>
        )}
        {resetToken && (
          <div className="mb-4 p-3 rounded-lg bg-amber-50 dark:bg-amber-900/30 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-sm space-y-2">
            <p className="font-medium">Môi trường development (chưa cấu hình email):</p>
            <p className="break-all font-mono text-xs">{resetToken}</p>
            <Link
              to={`/reset-password?token=${encodeURIComponent(resetToken)}`}
              className="inline-block rounded-lg bg-amber-600 px-3 py-1.5 text-white font-medium hover:bg-amber-700"
            >
              Đặt lại mật khẩu ngay
            </Link>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Email</label>
            <div className="relative">
              <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
              <input
                className="input-base pl-9"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoFocus
                placeholder="email@example.com"
              />
            </div>
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full py-3">
            {loading ? <><Loader2 className="w-5 h-5 animate-spin" /> Đang gửi...</> : "Gửi yêu cầu"}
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
