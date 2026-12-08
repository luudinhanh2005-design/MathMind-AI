import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useEffect, useState } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

/**
 * Chỉ cho phép admin (is_superuser hoặc role="admin") vào trang quản trị.
 * - Không có token -> /login.
 * - Không phải admin -> /.
 * - Lỗi fetch -> chặn (fail closed).
 */
export default function RequireAdmin() {
  const { baseUrl, token } = useAPI();
  const location = useLocation();
  const [checking, setChecking] = useState(true);
  const [allowed, setAllowed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const run = async () => {
      if (!token) {
        if (!cancelled) {
          setChecking(false);
          setAllowed(false);
        }
        return;
      }
      try {
        const api = getApiClient(baseUrl, token);
        const res = await api.get("/api/user/me");
        if (!cancelled) {
          const role = (res.data as any)?.role;
          setAllowed(Boolean((res.data as any)?.is_superuser) || role === "admin");
        }
      } catch {
        if (!cancelled) setAllowed(false);
      } finally {
        if (!cancelled) setChecking(false);
      }
    };
    run();
    return () => {
      cancelled = true;
    };
  }, [baseUrl, token]);

  if (!token) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  if (checking) {
    return (
      <div className="flex items-center justify-center h-64 text-slate-400">
        Kiểm tra quyền quản trị...
      </div>
    );
  }
  if (!allowed) {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}
