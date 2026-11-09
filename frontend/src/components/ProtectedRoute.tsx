import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAPI } from "../context/APIContext";

export default function ProtectedRoute() {
  const { token } = useAPI();
  const location = useLocation();

  if (!token) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  return <Outlet />;
}
