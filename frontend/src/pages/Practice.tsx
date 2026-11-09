import { useState, useEffect } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function Practice() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [topic, setTopic] = useState("Đại số");
  const [difficulty, setDifficulty] = useState("Trung bình");
  const [questionType, setQuestionType] = useState("tu_luan");
  const [question, setQuestion] = useState("");
  const [correctAnswer, setCorrectAnswer] = useState("");
  const [userAnswer, setUserAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [grading, setGrading] = useState(false);
  const [feedback, setFeedback] = useState<any>(null);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);

  useEffect(() => {
    loadHistory();
    loadStats();
  }, []);

  const loadHistory = async () => {
    try {
      const res = await api.get("/api/practice/history");
      setHistory(res.data || []);
    } catch (err) {
      console.error("Load history error", err);
    }
  };

  const loadStats = async () => {
    try {
      const res = await api.get("/api/practice/stats");
      setStats(res.data);
    } catch (err) {
      console.error("Load stats error", err);
    }
  };

  const generateQuestion = async () => {
    setLoading(true);
    setError("");
    setFeedback(null);
    try {
      const res = await api.post("/api/practice/generate", null, {
        params: {
          topic,
          difficulty,
          question_type: questionType,
        },
      });
      setQuestion(res.data.question || "");
      setCorrectAnswer(res.data.answer || "");
      setUserAnswer("");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tạo được câu hỏi");
    } finally {
      setLoading(false);
    }
  };

  const submitAnswer = async () => {
    if (!question) return;
    setGrading(true);
    try {
      const res = await api.post("/api/practice/grade", null, {
        params: {
          question,
          user_answer: userAnswer,
          correct_answer: correctAnswer,
          question_type: questionType,
        },
      });
      setFeedback(res.data);
      // Lưu attempt
      await api.post("/api/practice/attempts", {
        topic,
        difficulty,
        question,
        user_answer: userAnswer,
        correct_answer: correctAnswer,
        is_correct: res.data.is_correct,
      });
      // Award XP (20 XP cơ bản, cộng thêm 10 XP nếu đúng)
      const xpAmount = res.data.is_correct ? 30 : 5;
      try {
        await api.post("/api/gamification/award-xp", null, {
          params: { amount: xpAmount, reason: res.data.is_correct ? "correct" : "solve" },
        });
      } catch (xpErr) {
        console.error("Award XP error", xpErr);
      }
      loadHistory();
      loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Lỗi khi chấm điểm");
    } finally {
      setGrading(false);
    }
  };

  const typeLabels: Record<string, string> = {
    tu_luan: "Tự luận",
    trac_nghiem: "Trắc nghiệm",
    dung_sai: "Đúng/Sai",
  };

  return (
    <div className="max-w-5xl mx-auto py-6">
      <div className="flex justify-between items-start mb-6">
        <h2 className="text-2xl font-bold text-gray-900">Luyện tập & Quiz</h2>
        {stats && (
          <div className="flex gap-4 text-sm text-gray-600">
            <span>Tổng: <strong>{stats.total_attempts}</strong></span>
            <span>Đúng: <strong>{stats.correct_attempts}</strong></span>
            <span>Độ chính xác: <strong>{stats.accuracy_percent}%</strong></span>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Panel tạo câu hỏi */}
        <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Tạo câu hỏi</h3>
          <div className="space-y-3 mb-4">
            <div>
              <label className="block text-xs text-gray-600 mb-1">Chủ đề</label>
              <select
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                className="w-full p-2 border border-gray-300 rounded-md text-sm"
              >
                <option value="Đại số">Đại số</option>
                <option value="Hình học">Hình học</option>
                <option value="Số học">Số học</option>
                <option value="Xác suất">Xác suất & Thống kê</option>
                <option value="Lượng giác">Lượng giác</option>
                <option value="Tổ hợp">Tổ hợp</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">Độ khó</label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                className="w-full p-2 border border-gray-300 rounded-md text-sm"
              >
                <option value="Dễ">Dễ</option>
                <option value="Trung bình">Trung bình</option>
                <option value="Khó">Khó</option>
                <option value="Nâng cao">Nâng cao</option>
              </select>
            </div>
            <div>
              <label className="block text-xs text-gray-600 mb-1">Loại câu hỏi</label>
              <select
                value={questionType}
                onChange={(e) => setQuestionType(e.target.value)}
                className="w-full p-2 border border-gray-300 rounded-md text-sm"
              >
                <option value="tu_luan">Tự luận</option>
                <option value="trac_nghiem">Trắc nghiệm</option>
                <option value="dung_sai">Đúng/Sai</option>
              </select>
            </div>
            <button
              onClick={generateQuestion}
              disabled={loading}
              className="w-full bg-indigo-600 text-white py-2 rounded-md font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? "Đang tạo..." : "Tạo câu hỏi"}
            </button>
          </div>
        </div>

        {/* Panel làm bài */}
        <div className="lg:col-span-2 space-y-6">
          {error && (
            <div className="bg-red-50 border border-red-200 text-red-700 p-4 rounded">
              {error}
            </div>
          )}
          {question ? (
            <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
              <div className="flex justify-between items-center mb-4">
                <h3 className="text-sm font-semibold text-gray-700">Câu hỏi</h3>
                <span className="text-xs px-2 py-1 bg-indigo-100 text-indigo-700 rounded">
                  {typeLabels[questionType] || questionType}
                </span>
              </div>
              <div className="bg-gray-50 p-4 rounded border border-gray-100 text-sm text-gray-800 mb-4 whitespace-pre-wrap">
                {question}
              </div>
              <textarea
                className="w-full p-3 border border-gray-300 rounded-md"
                rows={4}
                value={userAnswer}
                onChange={(e) => setUserAnswer(e.target.value)}
                placeholder="Nhập câu trả lời của bạn..."
              ></textarea>
              <button
                onClick={submitAnswer}
                disabled={grading || !userAnswer.trim()}
                className="mt-4 w-full bg-indigo-600 text-white py-3 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                {grading ? "Đang chấm..." : "Nộp bài"}
              </button>
              {feedback && (
                <div
                  className={`mt-4 p-4 rounded border ${
                    feedback.is_correct
                      ? "bg-green-50 border-green-200"
                      : "bg-yellow-50 border-yellow-200"
                  }`}
                >
                  <p className={`text-sm font-semibold ${feedback.is_correct ? "text-green-800" : "text-yellow-800"} mb-2`}>
                    {feedback.is_correct ? "✓ Chính xác" : "✗ Cần xem lại"}
                  </p>
                  <p className="text-sm text-gray-700">{feedback.feedback}</p>
                </div>
              )}
            </div>
          ) : (
            <div className="bg-white p-6 rounded-lg shadow border border-gray-200 text-center text-gray-500">
              <p>Chưa có câu hỏi</p>
              <p className="text-sm mt-2">Chọn chủ đề và nhấn "Tạo câu hỏi" để bắt đầu</p>
            </div>
          )}
        </div>
      </div>

      {/* Lịch sử */}
      {history.length > 0 && (
        <div className="mt-8">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Lịch sử làm bài</h3>
          <div className="space-y-3">
            {history.slice(0, 5).map((item) => (
              <div
                key={item.id}
                className="p-4 bg-white rounded-lg border border-gray-200 flex justify-between items-center"
              >
                <div>
                  <p className="text-sm text-gray-700">{item.question?.slice(0, 120)}</p>
                  <p className="text-xs text-gray-500 mt-1">
                    {item.topic} • {item.difficulty}
                  </p>
                </div>
                <div className="text-right">
                  <p className={`text-sm font-medium ${item.is_correct ? "text-green-600" : "text-red-600"}`}>
                    {item.is_correct ? "✓ Đúng" : "✗ Sai"}
                  </p>
                  <p className="text-xs text-gray-400">
                    {new Date(item.created_at).toLocaleDateString("vi-VN")}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
