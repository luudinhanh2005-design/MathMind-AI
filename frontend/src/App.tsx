import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import Home from "./pages/Home";
import Solver from "./pages/Solver";
import Login from "./pages/Login";
import Register from "./pages/Register";
import MainLayout from "./components/MainLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import RequireTeacher from "./components/RequireTeacher";
import RequireParent from "./components/RequireParent";
import RequireAdmin from "./components/RequireAdmin";
import { ToastHost } from "./components/Toast";

// Lazy-loaded pages (giảm bundle ban đầu)
const Practice = lazy(() => import("./pages/Practice"));
const Profile = lazy(() => import("./pages/Profile"));
const MathStudio = lazy(() => import("./pages/MathStudio"));
const VisionOCR = lazy(() => import("./pages/VisionOCR"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const AdminUserManagement = lazy(() => import("./pages/AdminUserManagement"));
const AdminAIConfig = lazy(() => import("./pages/AdminAIConfig"));
const AdminMonitoring = lazy(() => import("./pages/AdminMonitoring"));
const AdminClassManagement = lazy(() => import("./pages/AdminClassManagement"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword"));
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
const ChangePassword = lazy(() => import("./pages/ChangePassword"));
const LearningAnalytics = lazy(() => import("./pages/LearningAnalytics"));
const ErrorDetection = lazy(() => import("./pages/ErrorDetection"));
const Courses = lazy(() => import("./pages/Courses"));
const Lesson = lazy(() => import("./pages/Lesson"));
const FormulaLibrary = lazy(() => import("./pages/FormulaLibrary"));
const TeacherDashboard = lazy(() => import("./pages/TeacherDashboard"));
const TeacherClassDetail = lazy(() => import("./pages/TeacherClassDetail"));
const ParentDashboard = lazy(() => import("./pages/ParentDashboard"));
const ParentChildReport = lazy(() => import("./pages/ParentChildReport"));

function PageFallback() {
  return (
    <div className="flex items-center justify-center h-64 text-slate-400">
      <Loader2 className="w-6 h-6 animate-spin mr-2" /> Đang tải...
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <ToastHost />
      <Suspense fallback={<PageFallback />}>
        <Routes>
          {/* Public pages - full screen, no sidebar */}
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />

          {/* App shell */}
          <Route element={<MainLayout />}>
            <Route path="/solve" element={<Solver />} />
            <Route path="/practice" element={<Practice />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/studio" element={<MathStudio />} />
            <Route path="/geometry" element={<MathStudio />} />
            <Route path="/vision" element={<VisionOCR />} />
            <Route path="/graphing" element={<MathStudio />} />
            <Route path="/analytics" element={<LearningAnalytics />} />
            <Route path="/error-check" element={<ErrorDetection />} />
            <Route path="/courses" element={<Courses />} />
            <Route path="/courses/:courseSlug" element={<Courses />} />
            <Route path="/courses/:courseSlug/lessons/:lessonSlug" element={<Lesson />} />
            <Route path="/formulas" element={<FormulaLibrary />} />

            {/* Teacher / Admin */}
            <Route element={<RequireTeacher />}>
              <Route path="/teacher" element={<TeacherDashboard />} />
              <Route path="/teacher/classes/:klassId" element={<TeacherClassDetail />} />
            </Route>

            <Route element={<RequireParent />}>
              <Route path="/parent" element={<ParentDashboard />} />
              <Route path="/parent/children/:studentId" element={<ParentChildReport />} />
            </Route>

            <Route element={<ProtectedRoute />}>
              <Route path="/change-password" element={<ChangePassword />} />
            </Route>

            {/* Admin */}
            <Route element={<RequireAdmin />}>
              <Route path="/admin" element={<AdminDashboard />} />
              <Route path="/admin/users" element={<AdminUserManagement />} />
              <Route path="/admin/classes" element={<AdminClassManagement />} />
              <Route path="/admin/ai" element={<AdminAIConfig />} />
              <Route path="/admin/monitoring" element={<AdminMonitoring />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

export default App;
