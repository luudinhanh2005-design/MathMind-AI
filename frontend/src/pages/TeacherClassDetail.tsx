import { useState, useEffect } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, CalendarClock, Pencil, Plus, Send, Trash2, UserMinus, X } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Textarea, Badge, EmptyState, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

interface Member {
  student_id: number;
  username: string;
  full_name: string | null;
  email: string | null;
  is_active: boolean;
  joined_at: string | null;
}

interface Assignment {
  id: number;
  title: string;
  content_json: string;
  due_at: string | null;
  created_at: string;
}

interface Submission {
  id: number;
  assignment_id: number;
  student_id: number;
  status: string;
  score: number | null;
  answers_json: string | null;
  feedback_json: string | null;
  submitted_at: string | null;
  graded_at: string | null;
}

function toLocalInput(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function formatDate(value: string | null | undefined): string {
  if (!value) return "Không có hạn";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("vi-VN");
}

export default function TeacherClassDetail() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const navigate = useNavigate();
  const { klassId } = useParams<{ klassId: string }>();

  const [klass, setKlass] = useState<any>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [submissions, setSubmissions] = useState<Submission[]>([]);
  const [sentMessages, setSentMessages] = useState<any[]>([]);
  const [parentMessages, setParentMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [memberUsername, setMemberUsername] = useState("");
  const [assignmentTitle, setAssignmentTitle] = useState("");
  const [assignmentContent, setAssignmentContent] = useState('{"q": "2x + 1 = 5"}');
  const [assignmentDue, setAssignmentDue] = useState("");
  const [gradeInputs, setGradeInputs] = useState<Record<number, { score: string; feedback: string }>>({});
  const [messageStudentId, setMessageStudentId] = useState("");
  const [messageContent, setMessageContent] = useState("");

  const [editing, setEditing] = useState<Assignment | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [editDue, setEditDue] = useState("");
  const [saving, setSaving] = useState(false);

  const loadAll = async () => {
    try {
      const [kRes, mRes, aRes, sRes, msgRes, pRes] = await Promise.all([
        api.get(`/api/teacher/classes/${klassId}`),
        api.get(`/api/teacher/classes/${klassId}/members/detail`),
        api.get(`/api/teacher/classes/${klassId}/assignments`),
        api.get(`/api/teacher/classes/${klassId}/submissions`),
        api.get("/api/teacher/messages"),
        api.get("/api/teacher/parent-messages"),
      ]);
      setKlass(kRes.data);
      setMembers(mRes.data || []);
      setAssignments(aRes.data || []);
      setSubmissions(sRes.data || []);
      setSentMessages(msgRes.data || []);
      setParentMessages(pRes.data || []);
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

  const removeMember = async (member: Member) => {
    if (!confirm(`Xóa ${member.username} khỏi lớp?`)) return;
    try {
      await api.delete(`/api/teacher/classes/${klassId}/members/${member.student_id}`);
      toast("Đã xóa học sinh khỏi lớp", "success");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không xóa được học sinh", "error");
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
        content_json: assignmentContent || "{}",
        due_at: assignmentDue || null,
      });
      toast("Đã tạo bài tập", "success");
      setAssignmentTitle("");
      setAssignmentDue("");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tạo được bài tập", "error");
    }
  };

  const openEdit = (assignment: Assignment) => {
    setEditing(assignment);
    setEditTitle(assignment.title);
    setEditContent(assignment.content_json || "{}");
    setEditDue(toLocalInput(assignment.due_at));
  };

  const saveAssignment = async () => {
    if (!editing) return;
    if (!editTitle.trim()) {
      toast("Tiêu đề không được để trống", "error");
      return;
    }
    setSaving(true);
    try {
      await api.put(`/api/teacher/classes/${klassId}/assignments/${editing.id}`, {
        title: editTitle.trim(),
        content_json: editContent,
        due_at: editDue || null,
      });
      toast("Đã cập nhật bài tập", "success");
      setEditing(null);
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không cập nhật được bài tập", "error");
    } finally {
      setSaving(false);
    }
  };

  const deleteAssignment = async (assignment: Assignment) => {
    if (!confirm(`Xóa bài tập "${assignment.title}"?`)) return;
    try {
      await api.delete(`/api/teacher/classes/${klassId}/assignments/${assignment.id}`);
      toast("Đã xóa bài tập", "success");
      await loadAll();
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không xóa được bài tập", "error");
    }
  };

  const gradeSubmission = async (submission: Submission) => {
    const input = gradeInputs[submission.id] || { score: "8.5", feedback: "" };
    const score = Number(input.score);
    if (!Number.isFinite(score)) {
      toast("Nhập điểm hợp lệ", "error");
      return;
    }
    try {
      await api.post(`/api/teacher/submissions/${submission.id}/grade`, {
        score,
        feedback: input.feedback || undefined,
      });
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
      await api.post("/api/teacher/messages", {
        student_id: studentId,
        content: messageContent.trim(),
        assignment_id: null,
      });
      toast("Đã gửi tin nhắn", "success");
      setMessageContent("");
      await loadAll();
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
      </div>
      <PageHeader
        title={klass?.name || `Chi tiết lớp ${klassId}`}
        subtitle={`Khối ${klass?.grade ?? "—"} · Quản lý học sinh, bài tập và chấm điểm`}
      />
      {klass?.description && <p className="text-sm text-slate-500 dark:text-slate-400">{klass.description}</p>}

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Học sinh trong lớp ({members.length})</h2>
        <div className="flex gap-2">
          <Input
            value={memberUsername}
            onChange={(e) => setMemberUsername(e.target.value)}
            placeholder="username hoặc email học sinh"
          />
          <Button onClick={addMember}><Plus className="w-4 h-4" /> Thêm</Button>
        </div>
        {members.length > 0 ? (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {members.map((member) => (
              <div key={member.student_id} className="flex items-center justify-between gap-2 py-2">
                <div>
                  <div className="text-sm font-medium text-slate-800 dark:text-slate-100">
                    {member.full_name || member.username}
                    <span className="ml-2 text-xs text-slate-500">@{member.username}</span>
                  </div>
                  <div className="text-xs text-slate-500">{member.email || "—"}</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={member.is_active ? "success" : "error"}>
                    {member.is_active ? "Hoạt động" : "Đã khóa"}
                  </Badge>
                  <Button variant="ghost" size="sm" onClick={() => removeMember(member)} title="Xóa khỏi lớp">
                    <UserMinus className="w-4 h-4" />
                  </Button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Chưa có học sinh" description="Thêm học sinh vào lớp bằng username hoặc email." />
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Bài tập</h2>
        <Input value={assignmentTitle} onChange={(e) => setAssignmentTitle(e.target.value)} placeholder="Tiêu đề bài tập" />
        <Textarea
          value={assignmentContent}
          onChange={(e) => setAssignmentContent(e.target.value)}
          placeholder='{"q": "2x + 1 = 5"}'
          className="font-mono text-sm"
          rows={3}
        />
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[220px]">
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Hạn nộp</label>
            <Input type="datetime-local" value={assignmentDue} onChange={(e) => setAssignmentDue(e.target.value)} />
          </div>
          <Button onClick={createAssignment}><Plus className="w-4 h-4" /> Tạo bài tập</Button>
        </div>

        <div className="pt-3 border-t border-slate-200 dark:border-slate-700">
          <h3 className="font-semibold text-slate-900 dark:text-white mb-2">Danh sách bài tập</h3>
          {assignments.length === 0 ? (
            <EmptyState title="Chưa có bài tập" />
          ) : (
            <div className="space-y-2">
              {assignments.map((a) => (
                <div key={a.id} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <div className="font-medium text-slate-900 dark:text-white">{a.title}</div>
                    <div className="text-xs text-slate-500 flex items-center gap-1 mt-0.5">
                      <CalendarClock className="w-3.5 h-3.5" /> {formatDate(a.due_at)}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="info">#{a.id}</Badge>
                    <Button variant="secondary" size="sm" onClick={() => openEdit(a)}>
                      <Pencil className="w-4 h-4" /> Sửa
                    </Button>
                    <Button variant="danger" size="sm" onClick={() => deleteAssignment(a)}>
                      <Trash2 className="w-4 h-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Bài làm ({submissions.length})</h2>
        {submissions.length === 0 ? (
          <EmptyState title="Chưa có bài làm" description="Học sinh chưa nộp bài nào." />
        ) : (
          <div className="space-y-3">
            {submissions.map((s) => {
              const input = gradeInputs[s.id] || { score: "8.5", feedback: "" };
              return (
                <div key={s.id} className="border border-slate-200 dark:border-slate-700 rounded-lg p-3 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <span className="font-medium text-slate-900 dark:text-white">Bài làm #{s.id}</span>
                      <span className="ml-2 text-xs text-slate-500">Bài {s.assignment_id} · Học sinh #{s.student_id}</span>
                    </div>
                    <Badge variant={s.status === "graded" ? "success" : "warning"}>{s.status}</Badge>
                  </div>
                  <pre className="text-xs bg-slate-50 dark:bg-slate-900 p-3 rounded-lg overflow-auto">{s.answers_json || "{}"}</pre>
                  {s.status === "graded" ? (
                    <div className="text-sm">
                      <span className="font-semibold">Điểm:</span> {s.score ?? "—"}
                      <div className="text-slate-600 dark:text-slate-300 text-xs mt-1">{s.feedback_json}</div>
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      <Input
                        type="number"
                        step="0.1"
                        min={0}
                        max={10}
                        value={input.score}
                        onChange={(e) =>
                          setGradeInputs((prev) => ({ ...prev, [s.id]: { ...input, score: e.target.value } }))
                        }
                        className="w-28"
                      />
                      <Input
                        value={input.feedback}
                        onChange={(e) =>
                          setGradeInputs((prev) => ({ ...prev, [s.id]: { ...input, feedback: e.target.value } }))
                        }
                        placeholder="Nhận xét (tùy chọn)"
                        className="flex-1 min-w-[180px]"
                      />
                      <Button onClick={() => gradeSubmission(s)}>Chấm</Button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Tin nhắn</h2>
        <div className="flex flex-wrap gap-2">
          <Input
            value={messageStudentId}
            onChange={(e) => setMessageStudentId(e.target.value)}
            placeholder="Chọn học sinh"
            list="class-students"
            className="w-48"
          />
          <datalist id="class-students">
            {members.map((m) => (
              <option key={m.student_id} value={m.student_id}>{m.full_name || m.username}</option>
            ))}
          </datalist>
          <Input
            value={messageContent}
            onChange={(e) => setMessageContent(e.target.value)}
            placeholder="Nội dung nhắn"
            className="flex-1 min-w-[200px]"
          />
          <Button onClick={sendMessage}><Send className="w-4 h-4" /> Gửi</Button>
        </div>

        <div className="grid md:grid-cols-2 gap-4 pt-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Đã gửi</h3>
            {sentMessages.length === 0 ? (
              <p className="text-xs text-slate-500">Chưa gửi tin nhắn nào.</p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {sentMessages.map((m) => (
                  <div key={m.id} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-sm">
                    <p className="text-slate-700 dark:text-slate-200">{m.content}</p>
                    <p className="text-xs text-slate-500 mt-1">Tới học sinh #{m.student_id} · {formatDate(m.created_at)}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-700 dark:text-slate-300 mb-2">Tin nhắn từ phụ huynh</h3>
            {parentMessages.length === 0 ? (
              <p className="text-xs text-slate-500">Chưa có tin nhắn từ phụ huynh.</p>
            ) : (
              <div className="space-y-2 max-h-64 overflow-y-auto">
                {parentMessages.map((m) => (
                  <div key={m.id} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-800/50 text-sm">
                    <p className="text-slate-700 dark:text-slate-200">{m.content}</p>
                    <p className="text-xs text-slate-500 mt-1">
                      Từ {m.parent_username || `phụ huynh #${m.parent_id}`} · học sinh {m.student_username || `#${m.student_id}`}
                      {m.subject ? ` · ${m.subject}` : ""}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </Card>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <Card className="w-full max-w-lg p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">Sửa bài tập</h3>
              <button onClick={() => setEditing(null)} className="p-1 text-slate-400 hover:text-slate-600" aria-label="Đóng">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Tiêu đề</label>
              <Input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Nội dung JSON</label>
              <Textarea value={editContent} onChange={(e) => setEditContent(e.target.value)} className="font-mono text-sm" rows={4} />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Hạn nộp</label>
              <Input type="datetime-local" value={editDue} onChange={(e) => setEditDue(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setEditing(null)}>Hủy</Button>
              <Button onClick={saveAssignment} disabled={saving} isLoading={saving}>Lưu</Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
