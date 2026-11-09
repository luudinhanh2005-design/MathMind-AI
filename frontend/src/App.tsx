import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Home from "./pages/Home";
import Solver from "./pages/Solver";
import Login from "./pages/Login";
import Register from "./pages/Register";
import MainLayout from "./components/MainLayout";
import ProtectedRoute from "./components/ProtectedRoute";

// Pages
import Chat from "./pages/Chat";
import Practice from "./pages/Practice";
import Profile from "./pages/Profile";
import GeometryStudio from "./pages/GeometryStudio";
import VisionOCR from "./pages/VisionOCR";
import AdminDashboard from "./pages/AdminDashboard";
import LearningAnalytics from "./pages/LearningAnalytics";
import ErrorDetection from "./pages/ErrorDetection";
import GraphingCalculator from "./pages/GraphingCalculator";
import Courses from "./pages/Courses";
import FormulaLibrary from "./pages/FormulaLibrary";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Public pages - full screen, no sidebar */}
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        {/* App shell */}
        <Route element={<MainLayout />}>
          <Route path="/solve" element={<Solver />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/practice" element={<Practice />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/geometry" element={<GeometryStudio />} />
          <Route path="/vision" element={<VisionOCR />} />
          <Route path="/graphing" element={<GraphingCalculator />} />
          <Route path="/analytics" element={<LearningAnalytics />} />
          <Route path="/error-check" element={<ErrorDetection />} />
          <Route path="/courses" element={<Courses />} />
          <Route path="/formulas" element={<FormulaLibrary />} />

          {/* Admin */}
          <Route element={<ProtectedRoute />}>
            <Route path="/admin" element={<AdminDashboard />} />
          </Route>
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
