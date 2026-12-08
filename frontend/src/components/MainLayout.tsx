import { useState, useEffect, useRef } from "react";
import { Outlet, NavLink, useNavigate, useLocation } from "react-router-dom";
import { useAPI } from "../context/APIContext";
import {
  LayoutDashboard,
  Bot,
  Sigma,
  LineChart,
  Dumbbell,
  BookOpen,
  FlaskConical,
  User,
  Shield,
  LogOut,
  Sun,
  Moon,
  Menu,
  X,
  Loader2,
} from "lucide-react";
import { ErrorBoundary } from "./ErrorBoundary";
import { GUEST_FLAG_KEY, TOKEN_KEY, UNAUTHORIZED_EVENT } from "../services/api";

const navGroups = [
  {
    title: "Học tập",
    items: [
      { to: "/solve", label: "Giải toán", icon: Bot },
      { to: "/practice", label: "Luyện tập", icon: Dumbbell },
      { to: "/courses", label: "Khóa học", icon: BookOpen },
      { to: "/formulas", label: "Công thức", icon: FlaskConical },
    ],
  },
  {
    title: "Công cụ",
    items: [
      { to: "/studio", label: "Math Studio", icon: LineChart },
      { to: "/vision", label: "Đọc ảnh", icon: Sigma },
      { to: "/error-check", label: "Sửa lỗi", icon: FlaskConical },
    ],
  },
  {
    title: "Cá nhân",
    items: [
      { to: "/analytics", label: "Tiến độ", icon: LayoutDashboard },
      { to: "/profile", label: "Hồ sơ", icon: User },
    ],
  },
];

const adminItems = [
  { to: "/admin", label: "Tổng quan", icon: Shield },
  { to: "/admin/users", label: "Người dùng", icon: User },
  { to: "/admin/classes", label: "Lớp học", icon: BookOpen },
  { to: "/admin/ai", label: "Cấu hình AI", icon: Bot },
  { to: "/admin/monitoring", label: "Giám sát", icon: LineChart },
];

export default function MainLayout() {
  const { token, setToken, baseUrl } = useAPI();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  // Tự tạo phiên khách khi chưa đăng nhập (bấm "Dùng thử" hoặc mở thẳng link chức năng).
  const [booting, setBooting] = useState(false);
  const [bootFailed, setBootFailed] = useState(false);
  const [bootKey, setBootKey] = useState(0);
  const guestTriedRef = useRef(false);
  const blockedRef = useRef(false);
  const [dark, setDark] = useState(() => {
    if (typeof window !== "undefined") return localStorage.getItem("theme") === "dark";
    return false;
  });

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => setSidebarOpen(false), [location.pathname]);

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(GUEST_FLAG_KEY);
    setToken(null);
    navigate("/login");
  };

  const isGuest =
    typeof localStorage !== "undefined" && localStorage.getItem(GUEST_FLAG_KEY) === "1";

  // Lấy hồ sơ để biết có phải admin (mục "Quản trị" chỉ hiện với superuser).
  const [me, setMe] = useState<{ username: string; is_superuser: boolean; role?: string } | null>(null);
  useEffect(() => {
    let cancelled = false;
    if (!token) {
      setMe(null);
      return;
    }
    fetch(`${baseUrl}/api/user/me`, { headers: { Authorization: `Bearer ${token}` } })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!cancelled) setMe(data);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [token, baseUrl]);

  // Token hết hạn (user thật) -> lớp api bắn sự kiện, đưa về trang đăng nhập.
  useEffect(() => {
    const onUnauthorized = () => {
      blockedRef.current = true;
      navigate("/login");
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [navigate]);

  // Chưa có phiên? Tự tạo phiên khách để dùng được mọi chức năng ngay,
  // không bắt người dùng đăng nhập (đúng tinh thần "Dùng thử miễn phí").
  useEffect(() => {
    if (token) {
      guestTriedRef.current = false;
      setBootFailed(false);
      return;
    }
    if (blockedRef.current || guestTriedRef.current) return;
    guestTriedRef.current = true;
    setBooting(true);
    fetch(`${baseUrl}/api/auth/guest`, { method: "POST" })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error("guest_failed"))))
      .then((data: { access_token: string }) => {
        localStorage.setItem(TOKEN_KEY, data.access_token);
        localStorage.setItem(GUEST_FLAG_KEY, "1");
        setToken(data.access_token);
      })
      .catch(() => setBootFailed(true))
      .finally(() => setBooting(false));
  }, [token, baseUrl, setToken, bootKey]);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 dark:bg-slate-900">
      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-[260px] bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 transform transition-transform duration-300 flex flex-col ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 flex items-center justify-between px-5 border-b border-slate-200 dark:border-slate-800">
          <NavLink to="/" className="flex items-center gap-2 font-bold text-xl text-primary-600 dark:text-primary-400">
            <Sigma className="w-6 h-6" /> MathMind AI
          </NavLink>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden p-1 text-slate-500">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-4 space-y-6">
          {navGroups.map((group) => (
            <div key={group.title}>
              <p className="px-3 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500 mb-2">
                {group.title}
              </p>
              <div className="space-y-1">
                {group.items.map((item) => (
                  <NavLink
                    key={item.to + item.label}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                        isActive
                          ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300"
                          : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                      }`
                    }
                  >
                    <item.icon className="w-5 h-5" /> {item.label}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}

          {token && me?.is_superuser && (
            <div>
              <p className="px-3 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500 mb-2">
                Quản trị
              </p>
              <div className="space-y-1">
                {adminItems.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                        isActive
                          ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300"
                          : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                      }`
                    }
                  >
                    <item.icon className="w-5 h-5" /> {item.label}
                  </NavLink>
                ))}
              </div>
            </div>
          )}

          {token && (me?.is_superuser || me?.role === "teacher") && (
            <div>
              <p className="px-3 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500 mb-2">
                Giáo viên
              </p>
              <div className="space-y-1">
                {[
                  { to: "/teacher", label: "Lớp của tôi" },
                ].map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                        isActive
                          ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300"
                          : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                      }`
                    }
                  >
                    <BookOpen className="w-5 h-5" /> {item.label}
                  </NavLink>
                ))}
              </div>
            </div>
          )}

          {token && (me?.is_superuser || me?.role === "parent") && (
            <div>
              <p className="px-3 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500 mb-2">
                Phụ huynh
              </p>
              <div className="space-y-1">
                {[{ to: "/parent", label: "Theo dõi con" }].map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition ${
                        isActive
                          ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300"
                          : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                      }`
                    }
                  >
                    <User className="w-5 h-5" /> {item.label}
                  </NavLink>
                ))}
              </div>
            </div>
          )}
        </nav>

        <div className="p-4 border-t border-slate-200 dark:border-slate-800">
          {token ? (
            <button onClick={logout} className="flex items-center gap-3 w-full px-3 py-2 rounded-lg text-sm font-medium text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition">
              <LogOut className="w-5 h-5" /> Đăng xuất
            </button>
          ) : (
            <NavLink to="/login" className="flex items-center gap-3 w-full px-3 py-2 rounded-lg text-sm font-medium bg-primary-600 text-white hover:bg-primary-700 transition">
              <User className="w-5 h-5" /> Đăng nhập
            </NavLink>
          )}
        </div>
      </aside>

      {/* Backdrop mobile */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="h-16 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between px-4 md:px-6 gap-4">
          <div className="flex items-center gap-3">
            <button onClick={() => setSidebarOpen(true)} className="lg:hidden p-2 text-slate-600 dark:text-slate-300">
              <Menu className="w-6 h-6" />
            </button>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => setDark(!dark)} className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 transition" aria-label="Toggle theme">
              {dark ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
            </button>
            {token && (
              <NavLink to="/profile" className="w-9 h-9 rounded-full bg-primary-100 dark:bg-primary-900/50 flex items-center justify-center text-primary-700 dark:text-primary-300 font-semibold">
                {(me?.username?.[0] ?? "U").toUpperCase()}
              </NavLink>
            )}
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          {booting ? (
            <div className="flex h-full items-center justify-center gap-2 text-slate-500 dark:text-slate-400">
              <Loader2 className="w-5 h-5 animate-spin" /> Đang tạo phiên dùng thử...
            </div>
          ) : bootFailed && !token ? (
            <div className="flex h-full flex-col items-center justify-center gap-4 text-center">
              <p className="text-lg font-semibold text-slate-900 dark:text-white">
                Chưa kết nối được máy chủ
              </p>
              <p className="max-w-sm text-sm text-slate-500 dark:text-slate-400">
                Kiểm tra backend đang chạy, rồi thử lại — hoặc đăng nhập bằng tài khoản có sẵn.
              </p>
              <div className="flex flex-wrap items-center justify-center gap-3">
                <button
                  className="btn-primary px-4 py-2"
                  onClick={() => {
                    guestTriedRef.current = false;
                    setBootFailed(false);
                    setBootKey((k) => k + 1);
                  }}
                >
                  Thử lại
                </button>
                <NavLink to="/login" className="btn-secondary px-4 py-2">
                  Đăng nhập
                </NavLink>
              </div>
            </div>
          ) : (
            <>
              {isGuest && (
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-800 dark:bg-amber-900/30 dark:text-amber-200">
                  <span>
                    Bạn đang ở <b>chế độ khách</b>. Đăng ký để giữ tiến độ, XP và lịch sử làm bài.
                  </span>
                  <NavLink
                    to="/register"
                    className="rounded-lg bg-amber-600 px-3 py-1.5 font-medium text-white hover:bg-amber-700"
                  >
                    Đăng ký ngay
                  </NavLink>
                </div>
              )}
              <ErrorBoundary>
                <Outlet />
              </ErrorBoundary>
            </>
          )}
        </main>
      </div>
    </div>
  );
}
