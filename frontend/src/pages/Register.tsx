import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { Sigma, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient, GUEST_FLAG_KEY, TOKEN_KEY } from "../services/api";

export default function Register() {
  const { setToken, baseUrl } = useAPI();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const isGuest =
    typeof localStorage !== "undefined" && localStorage.getItem(GUEST_FLAG_KEY) === "1";

  const passwordStrength = (() => {
    if (!password) return 0;
    let score = 0;
    if (password.length >= 8) score++;
    if (/[A-Z]/.test(password)) score++;
    if (/[0-9]/.test(password)) score++;
    if (/[^A-Za-z0-9]/.test(password)) score++;
    return score;
  })();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    if (password !== confirmPassword) {
      setError("Mật khẩu nhập lại không khớp");
      setLoading(false);
      return;
    }
    try {
      // Đang ở chế độ khách: nâng cấp chính tài khoản đó để giữ XP/lịch sử.
      const isGuest = localStorage.getItem(GUEST_FLAG_KEY) === "1";
      const api = getApiClient(baseUrl, isGuest ? localStorage.getItem(TOKEN_KEY) : null);
      const res = await api.post(
        isGuest ? "/api/auth/upgrade" : "/api/auth/register",
        { email, username, password, full_name: fullName }
      );
      const token = res.data.access_token;
      localStorage.setItem(TOKEN_KEY, token);
      localStorage.removeItem(GUEST_FLAG_KEY);
      setToken(token);
      navigate(isGuest ? "/practice" : "/solve");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Đăng ký thất bại");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex">
      <div className="hidden lg:flex lg:w-1/2 bg-primary-900 text-white relative items-center justify-center overflow-hidden">
        <div className="absolute inset-0 opacity-20">
          <svg className="w-full h-full" viewBox="0 0 400 400">
            <text x="60" y="80" fontSize="24" fill="white">∑</text>
            <text x="280" y="100" fontSize="20" fill="white">π</text>
            <text x="100" y="300" fontSize="28" fill="white">∫</text>
            <text x="250" y="330" fontSize="22" fill="white">√</text>
          </svg>
        </div>
        <div className="relative text-center px-12">
          <div className="w-20 h-20 mx-auto mb-6 bg-white/10 rounded-2xl flex items-center justify-center">
            <Sigma className="w-10 h-10" />
          </div>
          <h1 className="text-4xl font-bold mb-4">Bắt đầu hành trình toán học</h1>
          <p className="text-primary-200 text-lg">Tạo tài khoản để lưu tiến độ, nhận huy hiệu và luyện tập cá nhân hóa.</p>
        </div>
      </div>

      <div className="w-full lg:w-1/2 flex items-center justify-center bg-slate-50 dark:bg-slate-900 px-6 py-12">
        <div className="w-full max-w-md">
          <Link to="/" className="lg:hidden flex items-center justify-center gap-2 font-bold text-xl text-primary-600 mb-8">
            <Sigma className="w-6 h-6" /> MathMind AI
          </Link>
          <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-2">Tạo tài khoản miễn phí</h2>
          <p className="text-slate-500 dark:text-slate-400 mb-8">Bắt đầu học cùng gia sư AI của bạn ngay hôm nay.</p>

          {isGuest && (
            <div className="mb-4 p-3 rounded-lg bg-amber-50 dark:bg-amber-900/30 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-sm">
              Bạn đang ở <b>chế độ khách</b>. Tạo tài khoản để giữ lại tiến độ, XP và lịch sử làm bài đã có.
            </div>
          )}

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">{error}</div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Họ và tên</label>
              <input className="input-base" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Nguyễn Văn A" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Email</label>
              <input className="input-base" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="email@example.com" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Tên đăng nhập</label>
              <input className="input-base" value={username} onChange={(e) => setUsername(e.target.value)} required />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Mật khẩu</label>
              <div className="relative">
                <input className="input-base pr-12" type={showPassword ? "text" : "password"} value={password} onChange={(e) => setPassword(e.target.value)} required />
                <button type="button" onClick={() => setShowPassword(!showPassword)} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400">
                  {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                </button>
              </div>
              {password && (
                <div className="mt-2 flex gap-1">
                  {[1,2,3,4].map((i) => (
                    <div key={i} className={`h-1.5 flex-1 rounded ${i <= passwordStrength ? (passwordStrength < 3 ? "bg-amber-400" : "bg-green-500") : "bg-slate-200 dark:bg-slate-700"}`} />
                  ))}
                </div>
              )}
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1.5">Nhập lại mật khẩu</label>
              <input className="input-base" type="password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full py-3">
              {loading ? <><Loader2 className="w-5 h-5 animate-spin" /> Đang đăng ký...</> : "Tạo tài khoản"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-500 dark:text-slate-400">
            Đã có tài khoản?{" "}
            <Link to="/login" className="text-primary-600 dark:text-primary-400 font-medium hover:underline">Đăng nhập</Link>
          </p>
        </div>
      </div>
    </div>
  );
}
