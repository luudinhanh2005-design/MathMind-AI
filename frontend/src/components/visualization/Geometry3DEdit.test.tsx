import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { APIProvider } from "../../context/APIContext";
import { VisualizationCard } from "./VisualizationCard";
import { Geometry3DEditToolbar } from "./Graph3DCanvas";
import { emptyVisualizationSpec } from "../../types/visualization";
import type { VisualizationSpec } from "../../types/visualization";

function solidSpec(): VisualizationSpec {
  return {
    ...emptyVisualizationSpec(),
    kind: "geometry3d",
    title: "Hình chóp S.ABCD",
    geometry: {
      points: [
        { id: "A", x: -2, y: -2, z: 0, label: "A" },
        { id: "S", x: 0, y: 0, z: 3.2, label: "S" },
      ],
      elements: [{ type: "segment", pointIds: ["A", "S"] }],
    },
    analysis: { verified_by: "geometry3d", dimension: 3 },
  };
}

function renderCard(props: Record<string, unknown> = {}) {
  return renderToStaticMarkup(
    <APIProvider>
      <VisualizationCard spec={solidSpec()} height={300} {...props} />
    </APIProvider>
  );
}

describe("Phần 4 — sửa hình 3D trên hình", () => {
  it("thanh công cụ có chế độ ngang/đứng, snap, hoàn tác/làm lại/đặt lại", () => {
    const html = renderToStaticMarkup(
      <Geometry3DEditToolbar
        dragMode="z"
        onDragModeChange={() => {}}
        snap={false}
        onSnapToggle={() => {}}
        canUndo
        canRedo={false}
        onUndo={() => {}}
        onRedo={() => {}}
        onReset={() => {}}
      />
    );
    expect(html).toContain('data-testid="geometry3d-edit-toolbar"');
    expect(html).toContain('aria-pressed="true"');
    expect(html).toContain("Ngang (x,y)");
    expect(html).toContain("Đứng (z)");
    expect(html).toContain("Snap");
    expect(html).toContain('aria-label="Hoàn tác"');
    expect(html).toContain('aria-label="Làm lại"');
    expect(html).toContain('aria-label="Đặt lại hình"');
    const redoTag = html.match(/<button[^>]*aria-label="Làm lại"[^>]*>/)?.[0] ?? "";
    expect(redoTag).toContain("disabled");
  });

  it("sau khi kéo, thẻ không hiện dấu đã kiểm chứng cho tới khi backend xác nhận", () => {
    const edited = renderCard({
      editable: true,
      geometryStatus: "edited",
      onGeometryCommit: () => {},
    });
    expect(edited).toContain("Đã chỉnh sửa — chưa kiểm chứng lại");
    expect(edited).not.toContain("Đã kiểm chứng bằng SymPy");

    const checking = renderCard({
      editable: true,
      geometryStatus: "checking",
      onGeometryCommit: () => {},
    });
    expect(checking).toContain("Đã chỉnh sửa · đang kiểm chứng lại...");
    expect(checking).not.toContain("Đã kiểm chứng bằng SymPy");

    const idle = renderCard({
      editable: true,
      geometryStatus: "idle",
      onGeometryCommit: () => {},
    });
    expect(idle).toContain("Đã kiểm chứng bằng SymPy · kéo điểm/tâm/nhãn để di chuyển");
  });

  it("trang chỉ xem (không editable) giữ nhãn kéo để xoay như cũ", () => {
    const readonly = renderCard();
    expect(readonly).toContain("Hình khối 3D · kéo để xoay");
    expect(readonly).not.toContain("Đã chỉnh sửa");
    expect(readonly).not.toContain("kéo điểm/tâm/nhãn");
  });
});
