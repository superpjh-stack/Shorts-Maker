"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { use } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { WorkflowProgress } from "@/components/workflow-progress";
import { WorkflowSidebar } from "@/components/workflow-sidebar";
import { ShortsGrid } from "@/components/shorts-grid";
import { OverallProgressBar } from "@/components/overall-progress-bar";
import { BeeAnimationOverlay } from "@/components/bee-animation";
import { useJobStream } from "@/hooks/use-job-stream";
import { useJobStore } from "@/store/job-store";
import { apiClient } from "@/lib/api-client";

interface PageProps {
  params: Promise<{ id: string }>;
}

const pageVariants = {
  initial: { opacity: 0, y: 16 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" as const } },
};

export default function JobPage({ params }: PageProps) {
  const { id: jobId } = use(params);
  const router = useRouter();
  const confettiFired = useRef(false);

  useJobStream(jobId);

  const jobData = useJobStore((s) => s.getJob(jobId));
  const { steps, logs, videos, previewUrl } = jobData;

  // API에서 초기 잡 상태 로드 — SSE가 이전 이벤트를 재전송하지 않을 경우 대비
  const [apiPreviewUrl, setApiPreviewUrl] = useState<string | null>(null);
  const [apiDone, setApiDone] = useState(false);

  useEffect(() => {
    apiClient.getJob(jobId)
      .then((job) => {
        if (job.previewUrl) setApiPreviewUrl(job.previewUrl);
        if (job.status === "done" || job.status === "completed") setApiDone(true);
      })
      .catch(() => {/* 백엔드 미실행 시 무시 */});
  }, [jobId]);

  const effectivePreviewUrl = previewUrl || apiPreviewUrl;
  const allDone = steps.every((s) => s.status === "done") || apiDone;
  const hasError = steps.some((s) => s.status === "error");

  // Confetti on completion
  useEffect(() => {
    if (allDone && !confettiFired.current) {
      confettiFired.current = true;
      import("canvas-confetti").then((confetti) => {
        confetti.default({
          particleCount: 120,
          spread: 80,
          origin: { y: 0.5 },
          colors: ["#6366f1", "#8b5cf6", "#a78bfa", "#ffffff"],
        });
      });
    }
  }, [allDone]);

  return (
    <motion.div
      className="space-y-8"
      variants={pageVariants}
      initial="initial"
      animate="animate"
    >
      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <Link href="/" className="flex items-center gap-1 hover:text-foreground transition-colors">
          <ArrowLeft className="h-3.5 w-3.5" />
          홈으로
        </Link>
        <span>/</span>
        <span className="text-foreground font-medium">작업 #{jobId.slice(0, 8)}</span>
      </div>

      {/* Overall progress bar */}
      <OverallProgressBar steps={steps} />

      {/* 2-column layout: sidebar + main */}
      <div className="flex gap-8 items-start">
        <WorkflowSidebar steps={steps} />

        <div className="flex-1 min-w-0 space-y-8">
          {/* Bee character animation */}
          {!allDone && !hasError && (
            <BeeAnimationOverlay jobId={jobId} />
          )}

          {/* Workflow progress (stepper mobile-only, log/progress always) */}
          <section className="rounded-xl border p-6">
            <WorkflowProgress steps={steps} logs={logs} stepperClassName="md:hidden" />
          </section>

          {/* Collected Shorts */}
          {(videos.length > 0 || steps[0]?.status === "done") && (
            <section className="space-y-4">
              <h2 className="text-base font-semibold">
                수집된 Shorts{" "}
                {videos.length > 0 && (
                  <span className="text-muted-foreground font-normal text-sm">
                    ({videos.length}개)
                  </span>
                )}
              </h2>
              <ShortsGrid videos={videos} expectedCount={10} />
            </section>
          )}

          {/* Completion CTA banner */}
          {(allDone || effectivePreviewUrl) && (
            <div className="rounded-xl bg-gradient-brand p-px">
              <div className="rounded-[11px] bg-background p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
                <div>
                  <p className="font-semibold">모든 단계가 완료되었습니다!</p>
                  <p className="text-sm text-muted-foreground mt-1">
                    편집 영상을 확인하고 업로드하세요
                  </p>
                </div>
                <Button
                  size="lg"
                  className="bg-gradient-brand text-white border-0 hover:opacity-90"
                  onClick={() => router.push(`/job/${jobId}/preview`)}
                >
                  미리보기 &amp; 업로드
                </Button>
              </div>
            </div>
          )}

          {/* Error state */}
          {hasError && (
            <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
              작업 중 오류가 발생했습니다. 로그를 확인해 주세요.
              <div className="mt-3">
                <Button variant="outline" size="sm" asChild>
                  <Link href="/">새 작업 시작</Link>
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
    </motion.div>
  );
}
