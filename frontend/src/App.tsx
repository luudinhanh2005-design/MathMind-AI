import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Home from "./pages/Home";
import Solver from "./pages/Solver";
import Chat from "./pages/Chat";
import Practice from "./pages/Practice";
import Profile from "./pages/Profile";
import Login from "./pages/Login";
import Register from "./pages/Register";
import GeometryStudio from "./pages/GeometryStudio";
import VisionOCR from "./pages/VisionOCR";
import AdminDashboard from "./pages/AdminDashboard";
import LearningAnalytics from "./pages/LearningAnalytics";
import ErrorDetection from "./pages/ErrorDetection";
import GraphingCalculator from "./pages/GraphingCalculator";
import Courses from "./pages/Courses";
import FormulaLibrary from "./pages/FormulaLibrary";
import Navbar from "./components/Navbar";
import ProtectedRoute from "./components/ProtectedRoute";

function App() {
  return (
    <BrowserRouter>
      <div className="min-h-screen bg-gray-50">
        <Navbar />
        <main className="container mx-auto px-4 py-6">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/solve" element={<Solver />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              element={<ProtectedRoute />}
            >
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
              <Route path="/admin" element={<AdminDashboard />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
