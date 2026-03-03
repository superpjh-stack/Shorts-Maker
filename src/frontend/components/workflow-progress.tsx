"use client";

import { useState, useEffect, useRef } from "react";
import { CheckCircle2, Circle, Loader2, XCircle, ChevronDown, ChevronUp } from "lucide-react";
import { cn } from "@/lib/utils";
import type { WorkflowStep, StepStatus } from "@/types";

const statusIcon: Record<StepStatus, React.ReactNode> = {
  pending: <Circle className="h-5 w-5 text-muted-foreground" />,
  running: <Loader2 className="h-5 w-5 text-status-running animate-spin" />,
  done: <CheckCircle2 className="h-5 w-5 text-status-done" />,
  error: <XCircle className="h-5 w-5 text-status-error" />,
};

const statusLabel: Record<StepStatus, string> = {
  pending: "대기",
  running: "진행중",
  done: "완료",
  error: "오류",
};

const statusColor: Record<StepStatus, string> = {
  pending: "text-muted-foreground",
  running: "text-status-running animate-pulse",
  done: "text-status-done",
  error: "text-status-error",
};

// -- LogPanel subcomponent --

function LogPanel({ logs }: { logs: string[] }) {
  const [collapsed, setCollapsed] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!collapsed) {
      bottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [logs, collapsed]);

  return (
    <div className="glass-card rounded-xl overflow-hidden">
      <button
        onClick={() => setCollapsed((v) => !v)}
        className="w-full px-4 py-2 border-b flex items-center justify-between text-xs font-semibold text-muted-foreground hover:bg-muted/30 transition-colors"
      >
        <span>로그</span>
        {collapsed ? (
          <ChevronDown className="h-3.5 w-3.5" />
        ) : (
          <ChevronUp className="h-3.5 w-3.5" />
        )}
      </button>
      {!collapsed && (
        <div className="h-40 overflow-y-auto p-4 space-y-1 font-mono text-xs">
          {logs.map((line, i) => (
            <div
              key={i}
              className={cn(
                "animate-slide-in-log",
                line.toLowerCase().includes("error") ||
                  line.toLowerCase().includes("오류")
                  ? "text-status-error"
                  : "text-muted-foreground"
              )}
            >
              {line}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
      )}
    </div>
  );
}

// -- Main component --

interface WorkflowProgressProps {
  steps: WorkflowStep[];
  logs: string[];
  className?: string;
  stepperClassName?: string;
}

export function WorkflowProgress({ steps, logs, className, stepperClassName }: WorkflowProgressProps) {
  const runningStep = steps.find((s) => s.status === "running");

  return (
    <div className={cn("space-y-4", className)}>
      {/* Horizontal stepper */}
      <div className={stepperClassName}>
        <h2 className="text-sm font-semibold text-muted-foreground mb-4">
          작업 진행 상태
        </h2>

        <div className="flex items-start gap-0">
          {steps.map((step, index) => (
            <div key={step.id} className="flex items-center flex-1 last:flex-none">
              <div className="flex flex-col items-center gap-1.5 min-w-[60px]">
                {statusIcon[step.status]}
                <span className="text-xs font-medium">{step.label}</span>
                <span className={cn("text-xs", statusColor[step.status])}>
                  {statusLabel[step.status]}
                </span>
              </div>
              {index < steps.length - 1 && (
                <div
                  className={cn(
                    "flex-1 h-0.5 mt-[-20px]",
                    step.status === "done"
                      ? "bg-status-done"
                      : "bg-border"
                  )}
                />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Running step card - glass-card style */}
      {runningStep && (
        <div className="glass-card rounded-xl p-4 space-y-2">
          <div className="flex justify-between items-center">
            <span className="font-medium text-sm flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin text-status-running" />
              {runningStep.label}
              <span className="text-muted-foreground font-normal">
                {runningStep.message ?? "처리 중..."}
              </span>
            </span>
            {runningStep.progress !== undefined && (
              <span className="font-mono text-sm">{runningStep.progress}%</span>
            )}
          </div>
          {runningStep.progress !== undefined && (
            <div className="h-1.5 rounded-full bg-muted overflow-hidden">
              <div
                className="h-full bg-gradient-progress rounded-full transition-all"
                style={{ width: `${runningStep.progress}%` }}
              />
            </div>
          )}
        </div>
      )}

      {/* Log panel with collapse/expand + error highlighting + auto-scroll */}
      {logs.length > 0 && <LogPanel logs={logs} />}
    </div>
  );
}
