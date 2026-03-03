"use client";

import React from "react";
import Link from "next/link";
import { Loader2, Trash2 } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { formatDate } from "@/lib/utils";
import type { JobDetailResponse, JobParams } from "@/types";

// -- Status badge config --

const STATUS_CONFIG: Record<
  string,
  { label: string; classes: string }
> = {
  pending: { label: "대기중", classes: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400" },
  running: { label: "진행중", classes: "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400" },
  done: { label: "완료", classes: "badge-done" },
  completed: { label: "완료", classes: "badge-done" },
  error: { label: "오류", classes: "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400" },
};

function StatusBadge({ status }: { status: string }) {
  const config = STATUS_CONFIG[status] ?? STATUS_CONFIG.pending;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${config.classes}`}>
      {config.label}
    </span>
  );
}

// -- Mini workflow steps --

const MINI_STEPS = ["검색", "다운로드", "AI요약", "편집", "업로드"];

function miniStepStatus(
  jobStatus: string,
  stepIndex: number
): "done" | "running" | "error" | "pending" {
  if (jobStatus === "completed" || jobStatus === "done") return "done";
  if (jobStatus === "error") return stepIndex === 0 ? "error" : "pending";
  if (jobStatus === "running") {
    if (stepIndex < 1) return "done";
    if (stepIndex === 1) return "running";
    return "pending";
  }
  return "pending";
}

const stepDotClass: Record<string, string> = {
  done: "bg-status-done",
  running: "bg-status-running animate-pulse",
  error: "bg-status-error",
  pending: "bg-muted-foreground/30",
};

function MiniWorkflow({ status }: { status: string }) {
  return (
    <div className="flex items-center gap-1 mt-2">
      {MINI_STEPS.map((label, i) => {
        const s = miniStepStatus(status, i);
        return (
          <React.Fragment key={label}>
            <div className="flex flex-col items-center gap-0.5">
              <div className={`h-2 w-2 rounded-full ${stepDotClass[s]}`} />
              <span className="text-[9px] text-muted-foreground leading-none">
                {label}
              </span>
            </div>
            {i < MINI_STEPS.length - 1 && (
              <div
                className={`h-px w-3 flex-shrink-0 mb-2 ${
                  miniStepStatus(status, i) === "done"
                    ? "bg-status-done/60"
                    : "bg-muted-foreground/20"
                }`}
              />
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
}

// -- Suggestion keywords for empty state --

const SUGGEST_KEYWORDS = ["AI 트렌드", "K-POP 챌린지", "주식 뉴스"];

function makeSuggestParams(keyword: string): JobParams {
  return {
    keyword,
    videoCount: 10,
    language: "ko",
    maxDuration: 60,
    sortBy: "date",
    publishedWithin: "month",
  };
}

// -- Main component --

interface JobListProps {
  jobs: JobDetailResponse[];
  isLoading?: boolean;
  onDelete?: (jobId: string) => void;
  deletingId?: string;
  onSuggest?: (params: JobParams) => void;
}

export function JobList({
  jobs,
  isLoading = false,
  onDelete,
  deletingId,
  onSuggest,
}: JobListProps) {
  if (isLoading) {
    return (
      <div className="flex gap-4 overflow-x-auto pb-4 scrollbar-hide">
        {Array.from({ length: 3 }).map((_, i) => (
          <div key={i} className="flex-none w-64 rounded-xl border p-4 space-y-3">
            <Skeleton className="h-5 w-16" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-3 w-32" />
            <div className="flex gap-1">
              {Array.from({ length: 5 }).map((_, j) => (
                <Skeleton key={j} className="h-2 w-2 rounded-full" />
              ))}
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (jobs.length === 0) {
    return (
      <div className="py-16 flex flex-col items-center gap-6 text-center">
        <div className="text-6xl">🎬</div>
        <div>
          <p className="font-semibold text-lg">아직 작업이 없습니다</p>
          <p className="text-muted-foreground text-sm mt-1">
            키워드를 입력해 첫 Shorts를 만들어보세요
          </p>
        </div>
        {onSuggest && (
          <div className="flex gap-2 flex-wrap justify-center">
            {SUGGEST_KEYWORDS.map((keyword) => (
              <Button
                key={keyword}
                variant="outline"
                size="sm"
                onClick={() => onSuggest(makeSuggestParams(keyword))}
              >
                {keyword} →
              </Button>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="flex gap-4 overflow-x-auto pb-4 snap-x snap-mandatory scrollbar-hide">
      {jobs.slice(0, 6).map((job) => {
        const isDeleting = deletingId === job.id;

        return (
          <div
            key={job.id}
            className={`flex-none w-64 snap-start rounded-xl border p-4 transition-all duration-200 hover:shadow-md hover:border-transparent hover:bg-muted/30 animate-card-in ${
              isDeleting ? "opacity-50 pointer-events-none" : ""
            }`}
          >
            {/* Top: status badge + date */}
            <div className="flex items-center justify-between mb-3">
              <StatusBadge status={job.status} />
              <span className="text-xs text-muted-foreground">
                {formatDate(job.createdAt)}
              </span>
            </div>

            {/* Keyword as link */}
            <Link href={`/job/${job.id}`} className="block">
              <p className="font-semibold truncate mb-2">{job.keyword}</p>
              <MiniWorkflow status={job.status} />
            </Link>

            {/* Delete button */}
            {onDelete && (
              <div className="flex justify-end mt-3">
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                  onClick={() => onDelete(job.id)}
                  disabled={isDeleting}
                  aria-label="작업 삭제"
                >
                  {isDeleting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Trash2 className="h-3.5 w-3.5" />
                  )}
                </Button>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
