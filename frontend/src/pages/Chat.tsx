import { useState, useEffect } from "react";
import { Bot, User, Loader2, Plus, Trash2 } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Button, PageHeader, EmptyState } from "../components/ui";
import { MathText } from "../components/MathExpr";
import { toast } from "../components/Toast";

interface Message {
  id: number;
  session_id: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export default function Chat() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const [sessions, setSessions] = useState<any[]>([]);
  const [currentSession, setCurrentSession] = useState<any>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [newQuestion, setNewQuestion] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadSessions();
  }, []);

  const loadSessions = async () => {
    try {
      const res = await api.get("/api/user/chat/sessions");
      setSessions(res.data || []);
    } catch (err) {
      console.error(err);
    }
  };

  const loadMessages = async (sessionId: number) => {
    try {
      const res = await api.get(`/api/user/chat/sessions/${sessionId}/messages`);
      setMessages(res.data || []);
      const session = sessions.find((s) => s.id === sessionId);
      setCurrentSession(session || null);
    } catch (err) {
      console.error(err);
    }
  };

  const createSession = async () => {
    try {
      const res = await api.post("/api/chat/sessions", { title: "Cuộc trò chuyện mới" });
      setSessions([res.data, ...sessions]);
      setCurrentSession(res.data);
      setMessages([]);
    } catch (err) {
      toast("Không tạo được phiên mới", "error");
    }
  };

  const deleteSession = async (id: number) => {
    if (!confirm("Xóa phiên này?")) return;
    try {
      await api.delete(`/api/user/chat/sessions/${id}`);
      setSessions(sessions.filter((s) => s.id !== id));
      if (currentSession?.id === id) {
        setCurrentSession(null);
        setMessages([]);
      }
    } catch (err) {
      toast("Không xóa được phiên", "error");
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newQuestion.trim() || !currentSession) return;
    setLoading(true);
    try {
      const res = await api.post(`/api/chat/sessions/${currentSession.id}/solve`, {
        question: newQuestion,
        use_rag: true,
        draw: false,
        explain: true,
        mode: "solve",
      });
      const assistantMsg: Message = {
        id: Date.now(),
        session_id: currentSession.id,
        role: "assistant",
        content: res.data.answer || "",
        created_at: new Date().toISOString(),
      };
      setMessages((m) => [...m, assistantMsg]);
      setNewQuestion("");
      loadSessions();
    } catch (err) {
      toast("Gửi lỗi, thử lại", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)] -m-4 md:-m-6">
      <PageHeader
        title="Lịch sử hội thoại"
        subtitle="Tiếp tục cuộc trò chuyện với gia sư AI"
        action={
          <Button onClick={createSession} size="sm">
            <Plus className="w-4 h-4" /> Cuộc mới
          </Button>
        }
      />
      <div className="flex-1 flex overflow-hidden border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900">
        {/* Sidebar sessions */}
        <div className="w-72 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-y-auto">
          <div className="p-4 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm text-slate-700 dark:text-slate-200">
            Phiên gần đây
          </div>
          <div className="p-2 space-y-1">
            {sessions.length === 0 && <p className="text-sm text-slate-500 text-center py-4">Chưa có phiên nào</p>}
            {sessions.map((s) => (
              <div
                key={s.id}
                className={`group flex items-center justify-between p-3 rounded-lg cursor-pointer transition ${
                  currentSession?.id === s.id
                    ? "bg-primary-50 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300"
                    : "hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200"
                }`}
                onClick={() => loadMessages(s.id)}
              >
                <span className="text-sm truncate pr-2">{s.title}</span>
                <button onClick={(e) => { e.stopPropagation(); deleteSession(s.id); }} className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-red-600">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* Chat area */}
        <div className="flex-1 flex flex-col bg-slate-50 dark:bg-slate-900">
          <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-4">
            {!currentSession && (
              <EmptyState
                icon={<Bot className="w-12 h-12" />}
                title="Chọn một phiên hoặc tạo mới"
                description="Mọi hội thoại với gia sư AI sẽ được lưu lại tại đây."
                action={<Button onClick={createSession}>Tạo cuộc trò chuyện đầu tiên</Button>}
              />
            )}
            {messages.map((msg) => (
              <div key={msg.id} className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                {msg.role === "assistant" && <div className="w-8 h-8 rounded-lg bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center"><Bot className="w-5 h-5 text-primary-600" /></div>}
                <div className={`max-w-[75%] ${msg.role === "user" ? "bg-primary-600 text-white rounded-2xl rounded-tr-md" : "bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl rounded-tl-md"} p-4`}>
                  {msg.role === "assistant" ? (
                    <MathText text={msg.content} className="text-sm" />
                  ) : (
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  )}
                </div>
                {msg.role === "user" && <div className="w-8 h-8 rounded-lg bg-slate-200 dark:bg-slate-700 flex items-center justify-center"><User className="w-5 h-5 text-slate-600 dark:text-slate-300" /></div>}
              </div>
            ))}
            {loading && (
              <div className="flex gap-3">
                <div className="w-8 h-8 rounded-lg bg-primary-100 dark:bg-primary-900/40 flex items-center justify-center"><Bot className="w-5 h-5 text-primary-600 animate-pulse" /></div>
                <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-2xl rounded-tl-md p-4"><Loader2 className="w-4 h-4 animate-spin text-primary-600" /></div>
              </div>
            )}
          </div>
          {currentSession && (
            <form onSubmit={handleSend} className="p-4 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
              <div className="flex gap-2">
                <input
                  value={newQuestion}
                  onChange={(e) => setNewQuestion(e.target.value)}
                  placeholder="Nhập câu hỏi toán..."
                  className="input-base flex-1"
                  disabled={loading}
                />
                <Button type="submit" disabled={loading || !newQuestion.trim()} isLoading={loading}>Gửi</Button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
