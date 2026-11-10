import { useState, useEffect } from "react";
import { Outlet, NavLink, useNavigate, useLocation } from "react-router-dom";
import { useAPI } from "../context/APIContext";
import {
  LayoutDashboard,
  Bot,
  Sigma,
  Triangle,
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
  Search,
} from "lucide-react";
import { ErrorBoundary } from "./ErrorBoundary";

const navGroups = [
  {
    title: "Học tập",
    items: [
      { to: "/solve", label: "AI Tutor", icon: Bot },
      { to: "/chat", label: "Lịch sử", icon: LayoutDashboard },
      { to: "/practice", label: "Luyện tập", icon: Dumbbell },
      { to: "/courses", label: "Khóa học", icon: BookOpen },
      { to: "/formulas", label: "Công thức", icon: FlaskConical },
    ],
  },
  {
    title: "Công cụ",
    items: [
      { to: "/graphing", label: "Đồ thị", icon: LineChart },
      { to: "/geometry", label: "Hình học 2D", icon: Triangle },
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
  { to: "/admin", label: "Quản trị", icon: Shield },
];

export default function MainLayout() {
  const { token, setToken } = useAPI();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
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
    localStorage.removeItem("mathmind_token");
    setToken(null);
    navigate("/login");
  };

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

          {token && (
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
            <div className="hidden md:flex items-center bg-slate-100 dark:bg-slate-800 rounded-lg px-3 py-2 w-64 lg:w-80">
              <Search className="w-4 h-4 text-slate-400" />
              <input placeholder="Tìm bài toán, công thức..." className="bg-transparent ml-2 text-sm outline-none flex-1 text-slate-700 dark:text-slate-200 placeholder-slate-400" />
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={() => setDark(!dark)} className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 transition" aria-label="Toggle theme">
              {dark ? <Sun className="w-5 h-5" /> : <Moon className="w-5 h-5" />}
            </button>
            {token && (
              <NavLink to="/profile" className="w-9 h-9 rounded-full bg-primary-100 dark:bg-primary-900/50 flex items-center justify-center text-primary-700 dark:text-primary-300 font-semibold">
                U
              </NavLink>
            )}
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}
