import { useEffect, useState } from "react";
import { ArrowLeft, Send } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Textarea, Skeleton, EmptyState } from "../components/ui";
import { toast } from "../components/Toast";

import { useParams } from "react-router-dom";

export default function ParentChildReport() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const { studentId } = useParams<{ studentId: string }>();

  const [child, setChild] = useState<any>(null);
  const [stats, setStats] = useState<any>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [lessonProgress, setLessonProgress] = useState<any[]>([]);
  const [sentMessages, setSentMessages] = useState<any[]>([]);
  const [messageSubject, setMessageSubject] = useState("");
  const [messageContent, setMessageContent] = useState("");
  const [sending, setSending] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadChild = async () => {
    try {
      const res = await api.get("/api/parent/children");
      const list: any[] = res.data || [];
      setChild(list.find((c: any) => String(c.id) === studentId) || null);
      if (!child) {
        setError("Không tìm thấy học sinh trong danh sách quản lý");
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tải được danh sách học sinh");
    }
  };

  const loadStats = async () => {
    try {
      const res = await api.get(`/api/parent/children/${studentId}/stats`);
      setStats(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tải được báo cáo");
    } finally {
      setLoading(false);
    }
  };

  const loadMessages = async () => {
    try {
      const res = await api.get(`/api/parent/children/${studentId}/messages`);
      setMessages(res.data || []);
    } catch {
      // best-effort
    }
  };

  const loadLessonProgress = async () => {
    try {
      const res = await api.get(`/api/parent/children/${studentId}/lesson-progress`);
      setLessonProgress(res.data || []);
    } catch {
      // best-effort
    }
  };

  const loadSentMessages = async () => {
    try {
      const res = await api.get(`/api/parent/children/${studentId}/messages/sent`);
      setSentMessages(res.data || []);
    } catch {
      // best-effort
    }
  };

  const sendMessage = async () => {
    if (!messageContent.trim()) {
      toast("Nhập nội dung tin nhắn", "error");
      return;
    }
    setSending(true);
    try {
      await api.post(`/api/parent/children/${studentId}/messages`, {
        content: messageContent.trim(),
        subject: messageSubject.trim() || undefined,
      });
      toast("Đã gửi tin nhắn tới giáo viên", "success");
      setMessageContent("");
      setMessageSubject("");
      await loadSentMessages();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không gửi được tin nhắn", "error");
    } finally {
      setSending(false);
    }
  };

  useEffect(() => {
    loadChild();
    loadStats();
    loadMessages();
    loadLessonProgress();
    loadSentMessages();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [studentId]);

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Báo cáo học tập" subtitle="Đang tải..." />
        <Card className="p-6 space-y-3">
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="h-3 w-full" />
          <Skeleton className="h-3 w-1/2" />
        </Card>
      </div>
    );
  }

  if (error) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Báo cáo học tập" subtitle="" />
        <Card className="p-6 text-center">
          <p className="text-red-700 dark:text-red-400">{error}</p>
          <Button onClick={() => window.history.back()}>Quay lại</Button>
        </Card>
      </div>
    );
  }

  if (!child) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Báo cáo học tập" subtitle="" />
        <Card className="p-6 text-center">
          <p className="text-slate-600 dark:text-slate-300">Không có dữ liệu học sinh.</p>
          <Button onClick={() => window.history.back()}>Quay lại</Button>
        </Card>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="secondary" size="sm" onClick={() => window.history.back()}>
          <ArrowLeft className="w-4 h-4" /> Quay lại
        </Button>
        <PageHeader title={`Báo cáo: ${child.username}`} subtitle="Tiến độ học tập của con" />
      </div>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Tổng quan</h2>
        <div className="grid md:grid-cols-4 gap-3">
          <div className="p-3 rounded-lg bg-indigo-50 dark:bg-indigo-900/20">
            <div className="text-xs text-indigo-600 dark:text-indigo-400 uppercase font-semibold">Tổng bài làm</div>
            <div className="text-2xl font-bold text-slate-900 dark:text-white">{stats?.total_attempts ?? 0}</div>
          </div>
          <div className="p-3 rounded-lg bg-green-50 dark:bg-green-900/20">
            <div className="text-xs text-green-600 dark:text-green-400 uppercase font-semibold">Đúng</div>
            <div className="text-2xl font-bold text-slate-900 dark:text-white">{stats?.correct_attempts ?? 0}</div>
          </div>
          <div className="p-3 rounded-lg bg-blue-50 dark:bg-blue-900/20">
            <div className="text-xs text-blue-600 dark:text-blue-400 uppercase font-semibold">Độ chính xác</div>
            <div className="text-2xl font-bold text-slate-900 dark:text-white">{stats?.accuracy_percent ?? 0}%</div>
          </div>
          <div className="p-3 rounded-lg bg-purple-50 dark:bg-purple-900/20">
            <div className="text-xs text-purple-600 dark:text-purple-400 uppercase font-semibold">Chuỗi ngày học</div>
            <div className="text-2xl font-bold text-slate-900 dark:text-white">{stats?.streak_days ?? 0} ngày</div>
          </div>
        </div>
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Theo chủ đề</h2>
        {stats?.by_topic?.length ? (
          <div className="space-y-2">
            {stats.by_topic.map((t: any, i: number) => (
              <div key={i} className="flex items-center justify-between gap-2">
                <span className="text-sm text-slate-700 dark:text-slate-300">{t.label}</span>
                <div className="w-full h-2 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-indigo-600"
                    style={{ width: `${Math.max(10, t.accuracy)}%` }}
                  />
                </div>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  {t.correct}/{t.total} ({t.accuracy}%)
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có dữ liệu chủ đề" />
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Theo loại câu</h2>
        {stats?.by_type?.length ? (
          <div className="space-y-2">
            {stats.by_type.map((t: any, i: number) => (
              <div key={i} className="flex items-center justify-between gap-2">
                <span className="text-sm text-slate-700 dark:text-slate-300">{t.label}</span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  {t.correct}/{t.total} ({t.accuracy}%)
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có dữ liệu loại câu" />
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Tiến độ bài học</h2>
        {lessonProgress.length > 0 ? (
          <div className="space-y-2">
            {lessonProgress.map((lp: any, i: number) => (
              <div key={i} className="flex items-center justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-2 last:border-0">
                <div>
                  <div className="text-sm font-medium text-slate-900 dark:text-white">{lp.lesson_title}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {lp.course_title} · {lp.chapter_title} · {lp.status}
                  </div>
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400 text-right">
                  {lp.xp_awarded > 0 && <span>+{lp.xp_awarded} XP · </span>}
                  {lp.seconds_spent > 0 && <span>{Math.round(lp.seconds_spent / 60)} phút</span>}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có tiến độ bài học" description="Con chưa hoàn thành bài học nào." />
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Tin nhắn từ giáo viên</h2>
        {messages.length > 0 ? (
          <div className="space-y-2">
            {messages.map((m: any, i: number) => (
              <div key={i} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3">
                <div className="text-sm text-slate-700 dark:text-slate-200">{m.content}</div>
                <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  {m.created_at ? new Date(m.created_at).toLocaleString() : ""}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có tin nhắn" description="Giáo viên chưa gửi tin nhắn nào." />
        )}
      </Card>
      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Gửi tin nhắn tới giáo viên</h2>
        <Input
          value={messageSubject}
          onChange={(e) => setMessageSubject(e.target.value)}
          placeholder="Tiêu đề (tùy chọn)"
        />
        <Textarea
          value={messageContent}
          onChange={(e) => setMessageContent(e.target.value)}
          placeholder="Nội dung trao đổi với giáo viên..."
          rows={3}
        />
        <div className="flex justify-end">
          <Button onClick={sendMessage} disabled={sending} isLoading={sending}>
            {!sending && <Send className="w-4 h-4" />} Gửi
          </Button>
        </div>
        {sentMessages.length > 0 && (
          <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-700">
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300">Đã gửi</h3>
            {sentMessages.map((m: any) => (
              <div key={m.id} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                {m.subject && <div className="text-sm font-medium text-slate-800 dark:text-slate-100">{m.subject}</div>}
                <div className="text-sm text-slate-700 dark:text-slate-200">{m.content}</div>
                <div className="text-xs text-slate-500 mt-1">
                  {m.created_at ? new Date(m.created_at).toLocaleString("vi-VN") : ""}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">7 ngày gần nhất</h2>
        {stats?.last7?.length ? (
          <div className="space-y-2">
            {stats.last7.map((d: any, i: number) => (
              <div key={i} className="flex items-center justify-between gap-2">
                <span className="text-sm text-slate-700 dark:text-slate-300">{d.day}</span>
                <div className="w-full h-2 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-green-600"
                    style={{ width: `${Math.max(10, (d.correct / Math.max(1, d.total)) * 100)}%` }}
                  />
                </div>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  {d.correct}/{d.total}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có dữ liệu 7 ngày" />
        )}
      </Card>
    </div>
  );
}
