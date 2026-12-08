import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { Sigma, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient, GUEST_FLAG_KEY, TOKEN_KEY } from "../services/api";

export default function Login() {
  const { setToken, baseUrl } = useAPI();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const api = getApiClient(baseUrl, null);
      const res = await api.post("/api/auth/login", { username, password });
      const token = res.data.access_token;
      localStorage.setItem(TOKEN_KEY, token);
      localStorage.removeItem(GUEST_FLAG_KEY);
      setToken(token);
      navigate("/solve");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Đăng nhập thất bại");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex">
      {/* Left brand panel */}
      <div className="hidden lg:flex lg:w-1/2 bg-primary-900 text-white relative items-center justify-center overflow-hidden">
        <div className="absolute inset-0 opacity-20">
          <svg className="w-full h-full" viewBox="0 0 400 400">
            <text x="50" y="80" fontSize="24" fill="white">∫</text>
            <text x="300" y="60" fontSize="20" fill="white">π</text>
            <text x="80" y="200" fontSize="28" fill="white">∑</text>
            <text x="250" y="250" fontSize="22" fill="white">√</text>
            <text x="150" y="350" fontSize="24" fill="white">∞</text>
          </svg>
        </div>
        <div className="relative text-center px-12">
          <div className="w-20 h-20 mx-auto mb-6 bg-white/10 rounded-2xl flex items-center justify-center">
            <Sigma className="w-10 h-10" />
          </div>
          <h1 className="text-4xl font-bold mb-4">MathMind AI</h1>
          <p className="text-primary-200 text-lg">Think Better. Learn Smarter. Master Mathematics.</p>
        </div>
      </div>

      {/* Right form panel */}
      <div className="w-full lg:w-1/2 flex items-center justify-center bg-slate-50 dark:bg-slate-900 px-6 py-12">
        <div className="w-full max-w-md">
          <Link to="/" className="lg:hidden flex items-center justify-center gap-2 font-bold text-xl text-primary-600 mb-8">
            <Sigma className="w-6 h-6" /> MathMind AI
          </Link>
          <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-2">Chào mừng trở lại</h2>
          <p className="text-slate-500 dark:text-slate-400 mb-8">Đăng nhập để tiếp tục hành trình học toán của bạn.</p>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">{error}</div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Tên đăng nhập</label>
              <input className="input-base" value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Mật khẩu</label>
              <div className="relative">
                <input className="input-base pr-12" type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} required />
                <button type="button" onClick={() => setShowPassword(!showPassword)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600">
                  {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                </button>
              </div>
              <div className="mt-2 text-right">
                <Link to="/forgot-password" className="text-xs text-primary-600 dark:text-primary-400 hover:underline">
                  Quên mật khẩu?
                </Link>
              </div>
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full py-3">
              {loading ? <><Loader2 className="w-5 h-5 animate-spin" /> Đang đăng nhập...</> : "Đăng nhập"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
            Chưa có tài khoản?{" "}
            <Link to="/register" className="text-primary-600 dark:text-primary-400 font-medium hover:underline">Đăng ký ngay</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
