import { lazy } from "react";

export { SolutionHeader } from "./SolutionHeader";
export { SolveBar } from "./SolveBar";
export { StepList } from "./StepList";
export { StepCard } from "./StepCard";
export { MathBlock } from "./MathBlock";
export { ConclusionCard } from "./ConclusionCard";
export { VerificationChecklist } from "./VerificationChecklist";
/** Giữ tương thích ngược nhưng lazy-load mafs/mathjs (không nằm trong bundle chính). */
export const SolutionGraph = lazy(async () => {
  const module = await import("./SolutionGraph");
  return { default: module.SolutionGraph };
});
export { StepTutor } from "./StepTutor";
export { HistoryPanel } from "./HistoryPanel";
