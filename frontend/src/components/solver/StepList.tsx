import { StepCard } from "./StepCard";
import type { SolutionStep } from "../../types/solution";

interface Props {
  steps: SolutionStep[];
  activeStepId: string;
  understood: Set<string>;
  busyStepId?: string | null;
  onSelect: (stepId: string) => void;
  onToggleUnderstood: (stepId: string) => void;
}

export function StepList({
  steps,
  activeStepId,
  understood,
  busyStepId = null,
  onSelect,
  onToggleUnderstood,
}: Props) {
  return (
    <div className="space-y-3" aria-label="Các bước giải">
      {steps.map((step) => {
        const stepId = step.id || String(step.order);
        return (
          <StepCard
            key={stepId}
            step={step}
            active={activeStepId === stepId}
            understood={understood.has(stepId)}
            busy={busyStepId === stepId}
            onSelect={() => onSelect(stepId)}
            onToggleUnderstood={() => onToggleUnderstood(stepId)}
          />
        );
      })}
    </div>
  );
}
