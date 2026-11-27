import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GraduationCap, Shield } from "lucide-react";
import { useAPI } from "../context/APIContext";
import { getApiClient } from "../services/api";
import { Card, PageHeader, Button, Badge, EmptyState, Skeleton } from "../components/ui";
import { toast } from "../components/Toast";

export default function ParentDashboard() {
  const { baseUrl, token } = useAPI();
  const api = getApiClient(baseUrl, token);

  const [children, setChildren] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadChildren = async () => {
    try {
      const res = await api.get("/api/parent/children");
      setChildren(res.data || []);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Không tải được danh sách học sinh");
      toast(err.response?.data?.detail || "Không tải được danh sách học sinh", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadChildren();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <PageHeader
        title="Phụ huynh"
        subtitle="Theo dõi tiến độ học tập của con"
      />

      <Card className="p-6 space-y-3">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Học sinh của bạn</h2>
        {loading ? (
          <Card className="p-4 space-y-3">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-3 w-full" />
          </Card>
        ) : children.length === 0 ? (
          <Card className="p-6">
            <EmptyState
              icon={<GraduationCap className="w-12 h-12 text-slate-300" />}
              title="Chưa có học sinh nào được liên kết"
              description="Phụ huynh sẽ được quản trị viên liên kết với học sinh."
            />
          </Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {children.map((child: any) => (
              <Card key={child.id} className="p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-semibold text-slate-900 dark:text-white">{child.username}</h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">{child.email || "—"}</p>
                  </div>
                  <Badge variant={child.is_active ? "success" : "error"}>
                    {child.is_active ? "Hoạt động" : "Khóa"}
                  </Badge>
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400">ID học sinh: {child.id}</div>
                <Link to={`/parent/children/${child.id}`}>
                  <Button variant="secondary" size="sm" className="w-full">
                    <Shield className="w-4 h-4 mr-1" /> Xem báo cáo
                  </Button>
                </Link>
              </Card>
            ))}
          </div>
        )}
      </Card>

      {error && <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/10 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-300 text-sm">{error}</div>}
    </div>
  );
}
