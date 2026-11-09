import { useState, useEffect } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, Card, PageHeader, Badge, Textarea } from "../components/ui";

const TOPICS = ["Đại số", "Hình học", "Số học", "Xác suất", "Lượng giác", "Tổ hợp"];
const DIFFICULTIES = ["Dễ", "Trung bình", "Khó", "Nâng cao"];
const TYPES = [
  { id: "tu_luan", label: "Tự luận" },
  { id: "trac_nghiem", label: "Trắc nghiệm" },
  { id: "dung_sai", label: "Đúng/Sai" },
];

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
    } catch {}
  };

  const loadStats = async () => {
    try {
      const res = await api.get("/api/practice/stats");
      setStats(res.data);
    } catch {}
  };

  const generateQuestion = async () => {
    setLoading(true);
    setError("");
    setFeedback(null);
    try {
      const res = await api.post("/api/practice/generate", null, {
        params: { topic, difficulty, question_type: questionType },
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
      await api.post("/api/practice/attempts", {
        topic,
        difficulty,
        question,
        user_answer: userAnswer,
        correct_answer: correctAnswer,
        is_correct: res.data.is_correct,
      });
      const xp = res.data.is_correct ? 30 : 5;
      try {
        await api.post("/api/gamification/award-xp", null, {
          params: { amount: xp, reason: res.data.is_correct ? "correct" : "solve" },
        });
      } catch {}
      loadHistory();
      loadStats();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Lỗi");
    } finally {
      setGrading(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto">
      <PageHeader
        title="Luyện tập & Quiz"
        subtitle="Tạo bài tập theo chủ đề, nộp và nhận chấm điểm tự động"
        action={stats && (
          <div className="flex items-center gap-4 text-sm">
            <span className="text-slate-500">Tổng: <b className="text-slate-800 dark:text-slate-100">{stats.total_attempts}</b></span>
            <span className="text-slate-500">Đúng: <b className="text-green-600">{stats.correct_attempts}</b></span>
            <span className="text-primary-600 font-semibold">{stats.accuracy_percent}%</span>
          </div>
        )}
      />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5 h-fit">
          <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-200 mb-4">Thiết lập</h3>
          <div className="space-y-4">
            <div>
              <label className="block text-xs text-slate-500 mb-1.5">Chủ đề</label>
              <select value={topic} onChange={(e) => setTopic(e.target.value)} className="input-base text-sm">
                {TOPICS.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1.5">Độ khó</label>
              <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} className="input-base text-sm">
                {DIFFICULTIES.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs text-slate-500 mb-1.5">Loại</label>
              <div className="flex flex-wrap gap-2">
                {TYPES.map((t) => (
                  <button key={t.id} onClick={() => setQuestionType(t.id)} className={`px-3 py-1.5 text-xs rounded-full border transition ${questionType === t.id ? "bg-primary-600 text-white border-primary-600" : "bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"}`}>{t.label}</button>
                ))}
              </div>
            </div>
            <Button onClick={generateQuestion} disabled={loading} isLoading={loading} className="w-full">
              {loading ? "Đang tạo..." : "Tạo câu hỏi"}
            </Button>
          </div>
        </Card>

        <div className="lg:col-span-2 space-y-6">
          {error && <div className="p-4 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">{error}</div>}
          {question ? (
            <Card className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="font-semibold text-slate-800 dark:text-slate-100">Câu hỏi</h3>
                <Badge variant="info">{TYPES.find((t) => t.id === questionType)?.label}</Badge>
              </div>
              <div className="bg-slate-50 dark:bg-slate-800/50 p-4 rounded-lg border border-slate-200 dark:border-slate-700 text-sm text-slate-800 dark:text-slate-100 mb-4 whitespace-pre-wrap">{question}</div>
              <Textarea rows={4} value={userAnswer} onChange={(e) => setUserAnswer(e.target.value)} placeholder="Nhập câu trả lời..." />
              <Button onClick={submitAnswer} disabled={grading || !userAnswer.trim()} isLoading={grading} className="w-full mt-4">
                {grading ? "Đang chấm..." : "Nộp bài"}
              </Button>
              {feedback && (
                <div className={`mt-4 p-4 rounded-lg border ${feedback.is_correct ? "bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800" : "bg-amber-50 dark:bg-amber-900/20 border-amber-200 dark:border-amber-800"}`}>
                  <div className={`flex items-center gap-2 font-semibold mb-2 ${feedback.is_correct ? "text-green-700 dark:text-green-400" : "text-amber-700 dark:text-amber-400"}`}>
                    {feedback.is_correct ? <CheckCircle2 className="w-5 h-5" /> : <XCircle className="w-5 h-5" />}
                    {feedback.is_correct ? "Chính xác" : "Cần xem lại"}
                  </div>
                  <p className="text-sm text-slate-700 dark:text-slate-200">{feedback.feedback}</p>
                </div>
              )}
            </Card>
          ) : (
            <Card className="p-10 text-center text-slate-500 dark:text-slate-400">
              <p>Chọn chủ đề và nhấn "Tạo câu hỏi" để bắt đầu.</p>
            </Card>
          )}
        </div>
      </div>

      {/* History */}
      {history.length > 0 && (
        <Card className="mt-6 p-5">
          <h3 className="font-semibold text-slate-800 dark:text-slate-100 mb-4">Lịch sử làm bài</h3>
          <div className="space-y-2">
            {history.slice(0, 5).map((item) => (
              <div key={item.id} className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50">
                <div className="text-sm text-slate-700 dark:text-slate-200 truncate pr-4">{item.question?.slice(0, 100)}</div>
                <Badge variant={item.is_correct ? "success" : "error"}>{item.is_correct ? "Đúng" : "Sai"}</Badge>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
