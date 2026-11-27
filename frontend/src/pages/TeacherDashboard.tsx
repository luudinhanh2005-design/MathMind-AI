import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { GraduationCap, Plus } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Input, Badge, EmptyState, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

export default function TeacherDashboard() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);
  const navigate = useNavigate();

  const [classes, setClasses] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState("");
  const [grade, setGrade] = useState(6);
  const [description, setDescription] = useState("");

  const loadClasses = async () => {
    try {
      const res = await api.get("/api/teacher/classes");
      setClasses(res.data || []);
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tải được danh sách lớp", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClasses();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const createClass = async () => {
    if (!name.trim()) {
      toast("Vui lòng nhập tên lớp", "error");
      return;
    }
    try {
      const res = await api.post("/api/teacher/classes", { name: name.trim(), grade, description: description.trim() || undefined });
      toast("Đã tạo lớp thành công", "success");
      setName("");
      setDescription("");
      setGrade(6);
      await loadClasses();
      navigate(`/teacher/classes/${res.data.id}`);
    } catch (err: any) {
      toast(err.response?.data?.detail || "Không tạo được lớp", "error");
    }
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <PageHeader
        title="Giáo viên"
        subtitle="Quản lý lớp học, bài tập và chấm điểm cho học sinh"
        action={
          <Button onClick={createClass} disabled={loading || !name.trim()}>
            <Plus className="w-4 h-4" /> Tạo lớp
          </Button>
        }
      />

      <Card className="p-6 space-y-4">
        <div className="grid md:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Tên lớp</label>
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="VD: Toán 6A - K1" />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Khối</label>
            <Input type="number" min={1} max={12} value={grade} onChange={(e) => setGrade(Number(e.target.value) || 6)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">Mô tả</label>
            <Input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Mô tả ngắn" />
          </div>
        </div>
      </Card>

      <div>
        <h2 className="text-lg font-bold text-slate-900 dark:text-white mb-3">Danh sách lớp</h2>
        {loading ? (
          <Card className="p-6 space-y-3">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-2/3" />
          </Card>
        ) : classes.length === 0 ? (
          <Card>
            <EmptyState
              icon={<GraduationCap className="w-12 h-12 text-slate-300" />}
              title="Chưa có lớp nào"
              description="Tạo lớp đầu tiên để bắt đầu giao bài tập cho học sinh."
            />
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {classes.map((klass: any) => (
              <Card key={klass.id} className="p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-slate-900 dark:text-white">{klass.name}</h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">Khối {klass.grade}</p>
                  </div>
                  <Badge variant="info">Lớp {klass.id}</Badge>
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300 line-clamp-2">
                  {klass.description || "Chưa có mô tả"}
                </p>
                <div className="text-xs text-slate-500 dark:text-slate-400">
                  Học sinh: {klass.student_ids?.length ?? 0}
                </div>
                <Button onClick={() => navigate(`/teacher/classes/${klass.id}`)}>Quản lý lớp</Button>
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
