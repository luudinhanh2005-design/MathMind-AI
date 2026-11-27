import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useEffect, useState } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

/**
 * Chỉ cho phép vào trang dành cho giáo viên (teacher) hoặc admin.
 * - Không có token -> /login.
 * - Có token nhưng role != teacher -> /.
 * - Lỗi fetch -> chặn (fail closed).
 */
export default function RequireTeacher() {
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
          setAllowed(Boolean((res.data as any)?.is_superuser) || role === "teacher");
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
        Kiểm tra quyền giáo viên...
      </div>
    );
  }
  if (!allowed) {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}
