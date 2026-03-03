"use client";

import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { OverallProgressBar } from "@/components/overall-progress-bar";
import type { WorkflowStep, StepStatus } from "@/types";

const dotStyle: Record<StepStatus, string> = {
  pending: "bg-muted-foreground/30 border-2 border-muted-foreground/30",
  running: "bg-status-running border-2 border-status-running animate-pulse",
  done: "bg-status-done border-2 border-status-done",
  error: "bg-status-error border-2 border-status-error",
};

const labelColor: Record<StepStatus, string> = {
  pending: "text-muted-foreground",
  running: "text-status-running font-semibold",
  done: "text-status-done",
  error: "text-status-error",
};

const statusText: Record<StepStatus, string> = {
  pending: "대기",
  running: "진행 중",
  done: "완료",
  error: "오류",
};

interface WorkflowSidebarProps {
  steps: WorkflowStep[];
}

function StepIcon({ status }: { status: StepStatus }) {
  if (status === "done") {
    return (
      <motion.div
        initial={{ scale: 0, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: "spring", stiffness: 300, damping: 20 }}
      >
        <CheckCircle2 className="w-3 h-3 text-white stroke-2" />
      </motion.div>
    );
  }
  if (status === "error") {
    return <XCircle className="w-3 h-3 text-white stroke-2" />;
  }
  if (status === "running") {
    return <Loader2 className="w-3 h-3 text-white stroke-2 animate-spin" />;
  }
  return null;
}

export function WorkflowSidebar({ steps }: WorkflowSidebarProps) {
  return (
    <aside className="w-44 shrink-0 hidden md:block">
      <div className="sticky top-20 glass-card rounded-xl p-4">
        <p className="text-xs font-semibold text-muted-foreground mb-4 uppercase tracking-wide">
          진행 상태
        </p>

        <div className="relative">
          {steps.map((step, index) => (
            <div key={step.id} className="flex items-start gap-3 relative">
              {/* Vertical connector line */}
              {index < steps.length - 1 && (
                <div
                  className={cn(
                    "absolute left-[9px] top-5 w-0.5 h-8",
                    step.status === "done" ? "bg-status-done/60" : "bg-border"
                  )}
                />
              )}

              {/* Dot icon */}
              <div className="flex flex-col items-center mt-0.5 shrink-0">
                <div className={cn("w-5 h-5 rounded-full flex items-center justify-center", dotStyle[step.status])}>
                  <StepIcon status={step.status} />
                </div>
              </div>

              {/* Label + status */}
              <div className="pb-8 min-w-0">
                <p className={cn("text-xs font-medium leading-tight", labelColor[step.status])}>
                  {step.label}
                </p>
                <p className="text-[10px] text-muted-foreground leading-tight mt-0.5">
                  {step.status === "running" && step.progress !== undefined
                    ? `${step.progress}%`
                    : statusText[step.status]}
                </p>
              </div>
            </div>
          ))}
        </div>

        {/* Overall progress bar at bottom */}
        <div className="border-t pt-3 mt-1">
          <OverallProgressBar steps={steps} />
        </div>
      </div>
    </aside>
  );
}
