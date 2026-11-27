import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Plus } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Textarea, Badge, EmptyState, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

interface Submission {
  id: number;
  assignment_id: number;
  student_id: number;
  status: string;
  score: number | null;
  feedback_json: string | null;
  submitted_at: string | null;
  graded_at: string | null;
}

export default function TeacherClassDetail() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const navigate = useNavigate();
  const { klassId } = useParams<{ klassId: string }>();

  const [members, setMembers] = useState<number[]>([]);
  const [assignments, setAssignments] = useState<any[]>([]);
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [loading, setLoading] = useState(true);

  const [memberUsername, setMemberUsername] = useState("");
  const [assignmentTitle, setAssignmentTitle] = useState("");
  const [assignmentContent, setAssignmentContent] = useState('{"q": "2x + 1 = 5"}');
  const [gradeScore, setGradeScore] = useState("8.5");
  const [gradeFeedback, setGradeFeedback] = useState("");
  const [messageStudentId, setMessageStudentId] = useState("");
  const [messageContent, setMessageContent] = useState("");

  const loadAll = async () => {
    try {
      const [mRes, aRes, sRes] = await Promise.all([
        api.get(`/api/teacher/classes/${klassId}/members`),
        api.get(`/api/teacher/classes/${klassId}/assignments`),
        api.get(`/api/teacher/classes/${klassId}/submissions`),
      ]);
      setMembers(mRes.data || []);
      setAssignments(aRes.data || []);
      setSubmissions(sRes.data || []);
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tải được dữ liệu lớp", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [klassId]);

  const addMember = async () => {
    if (!memberUsername.trim()) {
      toast("Nhập tên đăng nhập học sinh", "error");
      return;
    }
    try {
      await api.post(`/api/teacher/classes/${klassId}/members`, { username: memberUsername.trim() });
      toast("Đã thêm học sinh vào lớp", "success");
      setMemberUsername("");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không thêm được học sinh", "error");
    }
  };

  const createAssignment = async () => {
    if (!assignmentTitle.trim()) {
      toast("Nhập tiêu đề bài tập", "error");
      return;
    }
    try {
      await api.post(`/api/teacher/classes/${klassId}/assignments`, {
        title: assignmentTitle.trim(),
        contentJson: assignmentContent,
        dueAt: null,
      });
      toast("Đã tạo bài tập", "success");
      setAssignmentTitle("");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tạo được bài tập", "error");
    }
  };

  const gradeSubmission = async (submissionId: number) => {
    const score = Number(gradeScore);
    if (!Number.isFinite(score)) {
      toast("Nhập điểm hợp lệ", "error");
      return;
    }
    try {
      await api.post(`/api/teacher/submissions/${submissionId}/grade`, { score, feedback: gradeFeedback || undefined });
      toast("Đã chấm bài", "success");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không chấm được bài", "error");
    }
  };

  const sendMessage = async () => {
    const studentId = Number(messageStudentId);
    if (!studentId || !messageContent.trim()) {
      toast("Chọn học sinh và nhập nội dung", "error");
      return;
    }
    try {
      await api.post("/api/teacher/messages", { student_id: studentId, content: messageContent.trim(), assignment_id: null });
      toast("Đã gửi tin nhắn", "success");
      setMessageContent("");
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không gửi được tin nhắn", "error");
    }
  };

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <PageHeader title="Chi tiết lớp" subtitle="Đang tải..." />
        <Card className="p-6"><Skeleton className="h-4 w-1/3" /></Card>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="secondary" size="sm" onClick={() => navigate("/teacher")}>
          <ArrowLeft className="w-4 h-4" /> Quay lại
        </Button>
        <PageHeader title={`Chi tiết lớp ${klassId}`} subtitle="Quản lý học sinh, bài tập và chấm điểm" />
      </div>
      <p className="text-sm text-slate-500">ID lớp: {klassId}</p>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Học sinh trong lớp ({members.length})</h2>
        <div className="flex gap-2">
          <Input value={memberUsername} onChange={(e) => setMemberUsername(e.target.value)} placeholder="username học sinh" />
          <Button onClick={addMember}><Plus className="w-4 h-4" /> Thêm</Button>
        </div>
        {members.length > 0 ? (
          <div className="flex flex-wrap gap-2">
            {members.map((id) => (
              <Badge key={id} variant="info">Học sinh #{id}</Badge>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có học sinh" description="Thêm học sinh vào lớp bằng username." />
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Bài tập</h2>
        <div className="flex gap-2">
          <Input value={assignmentTitle} onChange={(e) => setAssignmentTitle(e.target.value)} placeholder="Tiêu đề bài tập" />
          <Button onClick={createAssignment}><Plus className="w-4 h-4" /> Tạo</Button>
        </div>
        <Textarea value={assignmentContent} onChange={(e) => setAssignmentContent(e.target.value)} placeholder='{"q": "2x + 1 = 5"}' className="font-mono text-sm" />
        <div>
          <h3 className="font-semibold text-slate-900 dark:text-white mb-2">Danh sách bài tập</h3>
          {assignments.length === 0 ? (
            <EmptyState title="Chưa có bài tập" />
          ) : (
            <div className="space-y-2">
              {assignments.map((a) => (
                <div key={a.id} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3 flex items-center justify-between gap-2">
                  <div>
                    <div className="font-medium text-slate-900 dark:text-white">{a.title}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">ID {a.id}</div>
                  </div>
                  <Badge variant="info">Mã bài {a.id}</Badge>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Bài làm chờ chấm</h2>
        {submissions.length === 0 ? (
          <EmptyState title="Chưa có bài làm" description="Học sinh chưa nộp bài nào." />
        ) : (
          <div className="space-y-3">
            {submissions.map((s) => (
              <div key={s.id} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <span className="font-medium text-slate-900 dark:text-white">Bài làm #{s.id}</span>
                    <span className="ml-2 text-xs text-slate-500">Bài {s.assignment_id} - Học sinh #{s.student_id}</span>
                  </div>
                  <Badge variant={s.status === "graded" ? "success" : "warning"}>{s.status}</Badge>
                </div>
                <pre className="text-xs bg-slate-50 dark:bg-slate-900 p-3 rounded-lg overflow-auto">{s.answers_json}</pre>
                {s.status === "graded" ? (
                  <div className="text-sm">
                    <span className="font-semibold">Điểm:</span> {s.score ?? "—"}
                    <div className="text-slate-600 dark:text-slate-300">{s.feedback_json}</div>
                  </div>
                ) : (
                  <div className="flex gap-2">
                    <Input type="number" step="0.1" min={0} max={10} value={gradeScore} onChange={(e) => setGradeScore(e.target.value)} className="w-32" />
                    <Input value={gradeFeedback} onChange={(e) => setGradeFeedback(e.target.value)} placeholder="Nhận xét (tùy chọn)" className="flex-1" />
                    <Button onClick={() => gradeSubmission(s.id)}>Chấm</Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Tin nhắn</h2>
        <div className="flex gap-2">
          <Input value={messageStudentId} onChange={(e) => setMessageStudentId(e.target.value)} placeholder="student_id học sinh" type="number" className="w-40" />
          <Input value={messageContent} onChange={(e) => setMessageContent(e.target.value)} placeholder="Nội dung nhắn" />
          <Button onClick={sendMessage}>Gửi</Button>
        </div>
        {assignments.map((a) => (
          <div key={a.id} className="text-xs text-slate-500 dark:text-slate-400">
            Bài tập {a.id}: {a.title}
          </div>
        ))}
      </Card>
    </div>
  );
}
