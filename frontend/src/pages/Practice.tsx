import { useState } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function Practice() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [topic, setTopic] = useState("Đại số");
  const [difficulty, setDifficulty] = useState("Trung bình");
  const [question, setQuestion] = useState("");
  const [userAnswer, setUserAnswer] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [attempts, setAttempts] = useState<any[]>([]);

  const generateQuestion = async () => {
    setLoading(true);
    setError("");
    try {
      // Gọi backend tạo câu hỏi (sẽ bổ sung endpoint)
      const res = await api.post("/api/practice/generate", {
        topic,
        difficulty,
      });
      setQuestion(res.data.question || "");
      setUserAnswer("");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tạo được câu hỏi");
    } finally {
      setLoading(false);
    }
  };

  const submitAnswer = async () => {
    if (!question) return;
    setLoading(true);
    try {
      const res = await api.post("/api/practice/attempts", {
        topic,
        difficulty,
        question,
        user_answer: userAnswer,
        is_correct: undefined, // Backend sẽ chấm
      });
      setAttempts([res.data, ...attempts]);
      setUserAnswer("");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Lỗi khi nộp bài");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto py-6">
      <h2 className="text-2xl font-bold mb-6">Luyện tập</h2>
      <div className="bg-white p-6 rounded-lg shadow border border-gray-200">
        <div className="flex gap-4 mb-6">
          <select
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            className="p-2 border border-gray-300 rounded-md"
          >
            <option value="Đại số">Đại số</option>
            <option value="Hình học">Hình học</option>
            <option value="Số học">Số học</option>
            <option value="Xác suất">Xác suất & Thống kê</option>
          </select>
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="p-2 border border-gray-300 rounded-md"
          >
            <option value="Dễ">Dễ</option>
            <option value="Trung bình">Trung bình</option>
            <option value="Khó">Khó</option>
          </select>
          <button
            onClick={generateQuestion}
            disabled={loading}
            className="bg-indigo-600 text-white px-4 py-2 rounded-md hover:bg-indigo-700 disabled:opacity-50"
          >
            {loading ? "Đang tạo..." : "Tạo câu hỏi"}
          </button>
        </div>
        {error && (
          <div className="bg-red-50 border border-red-200 text-red-700 p-3 rounded text-sm mb-4">
            {error}
          </div>
        )}
        {question && (
          <div className="space-y-4">
            <h4 className="text-sm font-semibold text-gray-700">Câu hỏi:</h4>
            <div className="bg-gray-50 p-4 rounded border border-gray-100 text-sm text-gray-800 whitespace-pre-wrap">
              {question}
            </div>
            <div className="mt-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Đáp án của bạn
              </label>
              <textarea
                className="w-full p-3 border border-gray-300 rounded-md"
                rows={4}
                value={userAnswer}
                onChange={(e) => setUserAnswer(e.target.value)}
              ></textarea>
            </div>
            <button
              onClick={submitAnswer}
              disabled={loading || !userAnswer.trim()}
              className="bg-indigo-600 text-white px-6 py-3 rounded-lg font-medium hover:bg-indigo-700 disabled:opacity-50 w-full"
            >
              {loading ? "Đang chấm..." : "Nộp bài"}
            </button>
          </div>
        )}
        {attempts.length > 0 && (
          <div className="mt-8">
            <h4 className="text-sm font-semibold text-gray-700 mb-3">Lịch sử nộp bài</h4>
            <div className="space-y-2">
              {attempts.map((a, i) => (
                <div key={i} className="p-3 bg-gray-50 rounded border border-gray-100">
                  <div className="flex justify-between items-start mb-1">
                    <span className="text-xs font-medium text-gray-600">{a.topic}</span>
                    <span className="text-xs text-gray-500">{a.difficulty}</span>
                  </div>
                  <p className="text-sm text-gray-700 mb-1">{a.question}</p>
                  <p className="text-sm text-gray-600">Đáp án: {a.user_answer}</p>
                  {a.is_correct !== undefined && (
                    <p className={`text-xs font-medium ${
                      a.is_correct ? "text-green-600" : "text-red-600"
                    }`}>
                      {a.is_correct ? "✓ Chính xác" : "✗ Sai"}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
