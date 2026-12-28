import {
  CheckCircle2,
  HelpCircle,
  MinusCircle,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import type {
  VerificationChecklistGroup,
  VerificationCheckItem,
} from "../../types/solution";
import { MathText } from "../MathExpr";

interface VerificationLike {
  status?: string | null;
  detail?: string | null;
  checklist?: VerificationChecklistGroup[] | null;
  constraint_results?: VerificationCheckItem[] | null;
}

interface Props {
  verification?: VerificationLike | null;
  className?: string;
}

type GroupStatus = "pass" | "fail" | "unknown" | "na";

function normalizeStatus(status: unknown): GroupStatus {
  const value = String(status || "").toLowerCase();
  if (value === "pass" || value === "fail" || value === "unknown" || value === "na") {
    return value;
  }
  return "unknown";
}

const ICON_BY_STATUS: Record<GroupStatus, typeof CheckCircle2> = {
  pass: CheckCircle2,
  fail: XCircle,
  unknown: HelpCircle,
  na: MinusCircle,
};

const ICON_CLASS_BY_STATUS: Record<GroupStatus, string> = {
  pass: "text-emerald-600 dark:text-emerald-400",
  fail: "text-red-600 dark:text-red-400",
  unknown: "text-amber-500 dark:text-amber-400",
  na: "text-slate-400 dark:text-slate-500",
};

const ROW_CLASS_BY_STATUS: Record<GroupStatus, string> = {
  pass: "border-emerald-100 bg-emerald-50/60 dark:border-emerald-900/40 dark:bg-emerald-950/20",
  fail: "border-red-200 bg-red-50 dark:border-red-900/50 dark:bg-red-950/30",
  unknown: "border-amber-100 bg-amber-50/50 dark:border-amber-900/40 dark:bg-amber-950/20",
  na: "border-slate-100 bg-slate-50/70 dark:border-slate-700/60 dark:bg-slate-900/40",
};

/**
 * Hộp "Tem kiểm chứng toán học": 4 nhóm kết quả do `math_constraints`/SymPy
 * tính (điều kiện xác định, thử lại nghiệm gốc, biên tham số, từng bước).
 *
 * Không hiện dấu đạt giả: nhóm chưa kiểm tra được (`unknown`) hoặc không áp
 * dụng (`na`) luôn hiện rõ trạng thái tương ứng.
 */
export function VerificationChecklist({ verification, className = "" }: Props) {
  const rawGroups = verification?.checklist;
  const groups = Array.isArray(rawGroups)
    ? rawGroups.filter((group) => group && typeof group === "object")
    : [];
  if (groups.length === 0) return null;

  const failCount = groups.filter((group) => normalizeStatus(group.status) === "fail").length;
  const passCount = groups.filter((group) => normalizeStatus(group.status) === "pass").length;
  const summary =
    failCount > 0
      ? `Phát hiện ${failCount} lỗi cần sửa`
      : passCount > 0
        ? "Đã kiểm chứng bằng SymPy"
        : "Chưa đủ căn cứ kiểm chứng";
  const summaryClass =
    failCount > 0
      ? "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300"
      : passCount > 0
        ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300"
        : "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300";

  return (
    <section
      data-testid="verification-checklist"
      aria-label="Tem kiểm chứng toán học"
      className={`rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800 ${className}`}
    >
      <header className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">
          <ShieldCheck className="h-4 w-4 text-primary-600 dark:text-primary-400" />
          Tem kiểm chứng toán học
        </h3>
        <span
          data-testid="verification-summary"
          className={`inline-flex items-center rounded-full px-2.5 py-1 text-[11px] font-medium ${summaryClass}`}
        >
          {summary}
        </span>
      </header>

      <ul className="mt-3 space-y-2">
        {groups.map((group) => {
          const status = normalizeStatus(group.status);
          const Icon = ICON_BY_STATUS[status];
          const isPass = status === "pass";
          const title = isPass
            ? group.label || group.name
            : `${group.name || group.label}${
                status === "na"
                  ? " — không áp dụng"
                  : status === "unknown"
                    ? " — chưa kiểm tra được"
                    : ""
              }`;
          return (
            <li
              key={group.key || group.name}
              data-status={status}
              className={`flex items-start gap-2.5 rounded-lg border px-3 py-2 ${ROW_CLASS_BY_STATUS[status]}`}
            >
              <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${ICON_CLASS_BY_STATUS[status]}`} />
              <div className="min-w-0">
                <p
                  className={`text-xs font-semibold ${
                    status === "fail"
                      ? "text-red-800 dark:text-red-200"
                      : status === "pass"
                        ? "text-emerald-800 dark:text-emerald-200"
                        : "text-slate-700 dark:text-slate-200"
                  }`}
                >
                  {title}
                </p>
                {group.detail ? (
                  <MathText
                    text={group.detail}
                    className={`mt-0.5 text-[11px] leading-relaxed ${
                      status === "fail"
                        ? "text-red-700 dark:text-red-300"
                        : "text-slate-600 dark:text-slate-400"
                    }`}
                  />
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>

      <p className="mt-2.5 text-[11px] text-slate-500 dark:text-slate-400">
        Kết quả do SymPy và bộ ràng buộc toán học tính, không phải AI đoán.
      </p>
    </section>
  );
}
