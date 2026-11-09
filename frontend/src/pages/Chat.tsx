import { useState, useEffect } from "react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";

export default function Chat() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [sessions, setSessions] = useState<any[]>([]);
  [, setToken] = useAPI();
  const [currentSession, setCurrentSession] = useState<any>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [newQuestion, setNewQuestion] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadSessions();
  }, []);

  const loadSessions = async () => {
    try {
      const res = await api.get("/api/user/chat/sessions");
      setSessions(res.data || []);
    } catch (err: any) {
      console.error("Load sessions error", err);
    }
  };

  const loadMessages = async (sessionId: number) => {
    try {
      const res = await api.get(`/api/user/chat/sessions/${sessionId}/messages`);
      setMessages(res.data || []);
      const session = sessions.find((s) => s.id === sessionId);
      setCurrentSession(session || null);
    } catch (err: any) {
      console.error("Load messages error", err);
    }
  };

  const createSession = async () => {
    try {
      const res = await api.post("/api/chat/sessions", { title: "Cuộc trò chuyện mới" });
      setSessions([res.data, ...sessions]);
      setCurrentSession(res.data);
      setMessages([]);
    } catch (err: any) {
      alert("Không tạo được phiên trò chuyện");
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newQuestion.trim()) return;
    if (!currentSession) {
      await createSession();
    }
    setLoading(true);
    try {
      const res = await api.post(`/api/chat/sessions/${currentSession!.id}/solve`, {
        question: newQuestion,
        use_rag: true,
        draw: true,
        explain: true,
      });
      const assistantMsg = {
        id: Date.now(),
        session_id: currentSession!.id,
        role: "assistant",
        content: res.data.answer || "",
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setNewQuestion("");
      loadSessions();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Lỗi");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto py-6">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-2xl font-bold">Lịch sử trò chuyện</h2>
        <button
          onClick={createSession}
          className="bg-indigo-600 text-white px-4 py-2 rounded-md text-sm hover:bg-indigo-700"
        >
          Cuộc mới
        </button>
      </div>
      <div className="flex flex-col lg:flex-row gap-6 h-[70vh]">
        {/* Sidebar sessions */}
        <div className="w-full lg:w-1/4 border-r border-gray-200 p-4 bg-white rounded-lg shadow">
          <h3 className="text-sm font-semibold text-gray-700 mb-3">Phiên trò chuyện</h3>
          <div className="space-y-2 max-h-[60vh] overflow-y-auto">
            {sessions.length === 0 && (
              <p className="text-sm text-gray-500 text-center">Chưa có phiên nào</p>
            )}
            {sessions.map((s) => (
              <div
                key={s.id}
                onClick={() => loadMessages(s.id)}
                className={`p-2 rounded cursor-pointer text-sm ${
                  currentSession?.id === s.id
                    ? "bg-indigo-50 border border-indigo-200 text-indigo-700"
                    : "bg-gray-50 border border-gray-100 text-gray-700"
                }`}
              >
                {s.title}
              </div>
            ))}
          </div>
        </div>

        {/* Chat area */}
        <div className="flex-1 flex flex-col bg-white rounded-lg shadow border border-gray-200">
          <div className="p-4 border-b border-gray-200">
            <h3 className="text-sm font-semibold text-gray-700">
              {currentSession?.title || "Chọn phiên trò chuyện"}
            </h3>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.length === 0 && (
              <p className="text-sm text-gray-500 text-center mt-10">
                Chưa có tin nhắn. Hãy gửi câu hỏi đầu tiên.
              </p>
            )}
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${
                  msg.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                <div
                  className={`max-w-[80%] p-3 rounded-lg ${
                    msg.role === "user"
                      ? "bg-indigo-600 text-white"
                      : "bg-gray-100 text-gray-800"
                  }`}
                >
                  {msg.content}
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex justify-start">
                <div className="bg-gray-100 text-gray-800 p-3 rounded-lg animate-pulse">
                  Đang xử lý...
                </div>
              </div>
            )}
          </div>
          <form onSubmit={handleSend} className="p-4 border-t border-gray-200">
            <div className="flex gap-2">
              <input
                type="text"
                value={newQuestion}
                onChange={(e) => setNewQuestion(e.target.value)}
                placeholder="Nhập câu hỏi..."
                className="flex-1 p-2 border border-gray-300 rounded-md focus:ring-indigo-500 focus:border-indigo-500 disabled:opacity-50"
                disabled={loading}
              />
              <button
                type="submit"
                disabled={loading || !newQuestion.trim() || !currentSession}
                className="bg-indigo-600 text-white px-4 py-2 rounded-md font-medium hover:bg-indigo-700 disabled:opacity-50"
              >
                Gửi
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
