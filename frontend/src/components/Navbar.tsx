import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAPI } from "../context/APIContext";
import { GUEST_FLAG_KEY, TOKEN_KEY } from "../services/api";

export default function Navbar() {
  const { token, setToken } = useAPI();
  const location = useLocation();
  const navigate = useNavigate();

  const links = [
    { path: "/", label: "Trang chủ", requireAuth: false },
    { path: "/solve", label: "Giải toán", requireAuth: false },
    { path: "/chat", label: "Lịch sử", requireAuth: true },
    { path: "/practice", label: "Luyện tập", requireAuth: true },
    { path: "/studio", label: "Math Studio", requireAuth: false },
    { path: "/vision", label: "Đọc ảnh", requireAuth: false },
    { path: "/analytics", label: "Tiến độ", requireAuth: true },
    { path: "/error-check", label: "Sửa lỗi", requireAuth: false },
    { path: "/courses", label: "Khóa học", requireAuth: false },
    { path: "/teacher", label: "Giáo viên", requireAuth: true },
    { path: "/parent", label: "Phụ huynh", requireAuth: true },
    { path: "/formulas", label: "Công thức", requireAuth: false },
    { path: "/profile", label: "Hồ sơ", requireAuth: true },
  ];

  const handleLogout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(GUEST_FLAG_KEY);
    setToken(null);
    navigate("/login");
  };

  return (
    <nav className="bg-white border-b border-gray-200 sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between h-16">
          <div className="flex">
            <div className="flex-shrink-0 flex items-center">
              <Link to="/" className="flex items-center font-bold text-xl text-indigo-600">
                MathMind AI
              </Link>
            </div>
            <div className="hidden sm:ml-6 sm:flex sm:space-x-8">
              {links.map((link) => (
                link.requireAuth && !token ? null : (
                  <Link
                    key={link.path}
                    to={link.path}
                    className={`${
                      location.pathname === link.path
                        ? "text-indigo-600 font-medium"
                        : "text-gray-600 hover:text-indigo-600"
                    } px-3 py-2 rounded-md text-sm`}
                  >
                    {link.label}
                  </Link>
                )
              ))}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {token ? (
              <>
                <button
                  onClick={handleLogout}
                  className="text-sm text-gray-600 hover:text-red-600"
                >
                  Đăng xuất
                </button>
                <Link
                  to="/admin"
                  className="bg-indigo-600 text-white px-3 py-1.5 rounded-md text-xs font-medium hover:bg-indigo-700"
                >
                  Admin
                </Link>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="text-sm text-gray-600 hover:text-indigo-600"
                >
                  Đăng nhập
                </Link>
                <Link
                  to="/register"
                  className="bg-indigo-600 text-white px-3 py-1.5 rounded-md text-xs hover:bg-indigo-700"
                >
                  Đăng ký
                </Link>
              </>
            )}
          </div>
        </div>
      </div>
    </nav>
  );
}
