import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { SolutionHeader } from "./SolutionHeader";
import { StepCard } from "./StepCard";
import { ConclusionCard } from "./ConclusionCard";
import {
  emptyVisualizationSpec,
  normalizeVizExpression,
} from "../../types/visualization";
import type { SolutionStep, SolverSolution } from "../../types/solution";

const deltaStep: SolutionStep = {
  id: "s2",
  order: 2,
  title: "Tính biệt thức Δ",
  body: "Biệt thức cho biết số nghiệm.",
  math: ["\\Delta = b^2 - 4ac = (-5)^2 - 4\\cdot 2\\cdot 2 = 9"],
  kind: "calculate",
  concept: "Biệt thức",
  hints: ["Δ > 0: hai nghiệm phân biệt"],
  emphasis: ["(-5)^2"],
};

const solution: SolverSolution = {
  topic: "algebra",
  topic_label: "Đại số",
  title: "Giải phương trình bậc hai",
  source: "sympy",
  steps: [deltaStep],
  conclusion: "Vậy x = 1/2 hoặc x = 2.",
  graph: {
    expression: "2*x^2 - 5*x + 2",
    x_range: [-1, 3],
    y_range: [-2, 6],
    samples: [
      [0, 2],
      [1, -1],
      [2, 0],
    ],
    points: [
      { x: 1.25, y: -1.125, label: "Đỉnh" },
      { x: 0.5, y: 0, label: "Nghiệm" },
      { x: 2, y: 0, label: "Nghiệm" },
    ],
  },
  shortcuts: ["$a + b + c = -1 \\ne 0$"],
};

describe("SolutionHeader", () => {
  it("hiện đề bài và số bước", () => {
    const html = renderToStaticMarkup(
      <SolutionHeader solution={solution} question="2x² − 5x + 2 = 0" onSimilar={() => undefined} />
    );
    expect(html).toContain("Giải phương trình bậc hai");
    expect(html).toContain("1 bước");
    expect(html).toContain("Làm bài tương tự");
    expect(html).toContain("2x² − 5x + 2 = 0");
  });
});

describe("StepCard", () => {
  it("hiện nhãn mời hỏi AI khi chưa hiểu", () => {
    const html = renderToStaticMarkup(
      <StepCard
        step={deltaStep}
        active={false}
        understood={false}
        onSelect={() => undefined}
        onToggleUnderstood={() => undefined}
      />
    );
    expect(html).toContain("Bước 2: Tính biệt thức");
    expect(html).toContain("Nhấn để hỏi AI");
    expect(html).toContain("Đánh dấu đã hiểu");
  });

  it("tô đỏ đoạn emphasis trong công thức", () => {
    const html = renderToStaticMarkup(
      <StepCard
        step={deltaStep}
        active
        understood={false}
        onSelect={() => undefined}
        onToggleUnderstood={() => undefined}
      />
    );
    expect(html).toContain("Đang xem");
    expect(html).toContain("#dc2626");
  });

  it("không in lặp tiền tố Bước khi title rỗng", () => {
    const html = renderToStaticMarkup(
      <StepCard
        step={{ ...deltaStep, order: 3, title: "" }}
        active={false}
        understood={false}
        onSelect={() => undefined}
        onToggleUnderstood={() => undefined}
      />
    );
    expect(html).toContain("Bước 3");
    expect(html).not.toContain("Bước 3: Bước");
  });

  it("hiện cảnh báo khi backend đánh dấu bước đáng ngờ", () => {
    const html = renderToStaticMarkup(
      <StepCard
        step={{ ...deltaStep, warning: "Góc 0° là không thể." }}
        active={false}
        understood={false}
        onSelect={() => undefined}
        onToggleUnderstood={() => undefined}
      />
    );
    expect(html).toContain("Góc 0° là không thể.");
  });
});

describe("ConclusionCard", () => {
  it("có nút vẽ đồ thị parabol khi có graph", () => {
    const html = renderToStaticMarkup(
      <ConclusionCard
        conclusion={solution.conclusion}
        graph={solution.graph}
        onToggleGraph={() => undefined}
      />
    );
    expect(html).toContain("Kết luận");
    expect(html).toContain("Vẽ đồ thị parabol");
  });

  it("không hiện nút đồ thị khi bài không có graph", () => {
    const html = renderToStaticMarkup(
      <ConclusionCard conclusion={solution.conclusion} graph={null} />
    );
    expect(html).not.toContain("Vẽ đồ thị");
  });

  it("ưu tiên visualizations (spec v1) hơn graph cũ khi cả hai cùng có", () => {
    const html = renderToStaticMarkup(
      <ConclusionCard
        conclusion={solution.conclusion}
        graph={solution.graph}
        visualizations={[
          {
            ...emptyVisualizationSpec(),
            title: "Đồ thị sin",
            expressions: [
              normalizeVizExpression({ id: "f1", kind: "explicit", expression: "sin(x)" }),
            ],
          },
        ]}
        onToggleGraph={() => undefined}
      />
    );
    // Nhãn nút lấy từ biểu thức của visualization (sin → "Vẽ đồ thị"),
    // không dùng graph parabol cũ.
    expect(html).toContain(">Vẽ đồ thị<");
    expect(html).not.toContain("Vẽ đồ thị parabol");
  });

  it("dựng spec từ graph cũ khi không có visualizations", () => {
    const html = renderToStaticMarkup(
      <ConclusionCard
        conclusion={solution.conclusion}
        graph={solution.graph}
        onToggleGraph={() => undefined}
      />
    );
    expect(html).toContain("Vẽ đồ thị parabol");
  });
});
