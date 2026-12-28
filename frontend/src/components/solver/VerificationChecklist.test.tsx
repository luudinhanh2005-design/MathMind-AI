import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { VerificationChecklist } from "./VerificationChecklist";

const groups = [
  {
    key: "dieu_kien_xac_dinh",
    name: "Điều kiện xác định",
    label: "Đã kiểm tra điều kiện xác định",
    status: "pass",
    detail: "Căn thức xác định tại 5.",
    items: [],
  },
  {
    key: "nghiem_ngoai_lai",
    name: "Nghiệm ngoại lai",
    label: "Đã thử lại nghiệm gốc (loại bỏ nghiệm ngoại lai)",
    status: "fail",
    detail: "Nghiệm 1 không thỏa mãn phương trình ban đầu (nghiệm ngoại lai).",
    items: [],
  },
  {
    key: "bien_tham_so",
    name: "Biên tham số (a = 0)",
    label: "Đã kiểm tra biên tham số (a = 0)",
    status: "na",
    detail: "Không áp dụng: hệ số bậc hai không chứa tham số.",
    items: [],
  },
  {
    key: "buoc_bien_doi",
    name: "Tương đương từng bước",
    label: "Đã kiểm tra tương đương từng bước",
    status: "unknown",
    detail: "Chưa kiểm tra được tính tương đương từng bước.",
    items: [],
  },
];

describe("VerificationChecklist", () => {
  it("hiện đủ 4 nhóm và tổng kết số lỗi", () => {
    const html = renderToStaticMarkup(
      <VerificationChecklist verification={{ status: "failed", checklist: groups }} />
    );
    expect(html).toContain("Tem kiểm chứng toán học");
    expect(html).toContain("Phát hiện 1 lỗi cần sửa");
    expect(html).toContain("Đã kiểm tra điều kiện xác định");
    expect(html).toContain("Nghiệm ngoại lai");
    expect(html).toContain("Biên tham số (a = 0) — không áp dụng");
    expect(html).toContain("Tương đương từng bước — chưa kiểm tra được");
    expect(html).toContain('data-status="fail"');
  });

  it("hiện nhãn đã kiểm chứng khi mọi nhóm đạt", () => {
    const html = renderToStaticMarkup(
      <VerificationChecklist
        verification={{ status: "verified", checklist: [groups[0]] }}
      />
    );
    expect(html).toContain("Đã kiểm chứng bằng SymPy");
  });

  it("không render khi chưa có checklist", () => {
    expect(
      renderToStaticMarkup(<VerificationChecklist verification={{ status: "verified" }} />)
    ).toBe("");
    expect(renderToStaticMarkup(<VerificationChecklist verification={null} />)).toBe("");
  });
});
