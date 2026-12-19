import { useLocation, useNavigate } from "react-router-dom";
import { LineChart, Shapes, Sparkles } from "lucide-react";
import { PageHeader } from "../ui";
import { GraphTool } from "./graph/GraphTool";
import { GeometryTool } from "./geometry/GeometryTool";
import { VisualizationPlayground } from "../visualization/VisualizationPlayground";

type StudioTool = "graph" | "geometry" | "explore";

export default function MathStudio() {
  const location = useLocation();
  const navigate = useNavigate();
  const tool: StudioTool = location.pathname.includes("geometry")
    ? "geometry"
    : location.pathname.includes("explore")
      ? "explore"
      : "graph";

  const switchTool = (next: StudioTool) => {
    navigate(
      next === "geometry" ? "/geometry" : next === "explore" ? "/explore" : "/graphing"
    );
  };

  const tabs = [
    { id: "graph" as const, label: "Đồ thị hàm số", icon: LineChart },
    { id: "geometry" as const, label: "Hình học phẳng", icon: Shapes },
    { id: "explore" as const, label: "Khám phá tương tác", icon: Sparkles },
  ];

  return (
    <div className="max-w-7xl mx-auto">
      <PageHeader
        title="Math Studio"
        subtitle="Vẽ đồ thị và dựng hình học trực tiếp trên trình duyệt — kéo tham số, snap, đo độ dài và xuất ảnh"
      />

      <div
        role="tablist"
        aria-label="Chọn công cụ"
        className="mb-5 inline-flex flex-wrap items-center gap-1 rounded-xl border border-slate-200 bg-slate-100 p-1 dark:border-slate-700 dark:bg-slate-800"
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = tool === tab.id;
          return (
            <button
              key={tab.id}
              role="tab"
              aria-selected={active}
              onClick={() => switchTool(tab.id)}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
                active
                  ? "bg-white text-primary-700 shadow-sm dark:bg-slate-900 dark:text-primary-300"
                  : "text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200"
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {tool === "graph" ? (
        <GraphTool />
      ) : tool === "geometry" ? (
        <GeometryTool />
      ) : (
        <VisualizationPlayground />
      )}
    </div>
  );
}
