"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { WorkflowProgress } from "@/components/workflow-progress";
import { useJobStream } from "@/hooks/use-job-stream";
import { useJobStore } from "@/store/job-store";

const COUNTDOWN_SECONDS = 3;

interface InlineProgressPanelProps {
  jobId: string;
  onComplete?: () => void;
}

export function InlineProgressPanel({ jobId, onComplete }: InlineProgressPanelProps) {
  useJobStream(jobId);

  const router = useRouter();
  const { steps, logs, youtubeUrl, previewUrl } = useJobStore((s) => s.getJob(jobId));

  const allDone = steps.every((s) => s.status === "done");
  const hasError = steps.some((s) => s.status === "error");
  const errorStep = steps.find((s) => s.status === "error");

  // --- Auto-navigate countdown on edit_done ---
  const [countdown, setCountdown] = useState<number | null>(null);
  const [cancelled, setCancelled] = useState(false);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Start countdown when previewUrl appears (edit_done), but not on error
  useEffect(() => {
    if (previewUrl && countdown === null && !cancelled && !hasError) {
      setCountdown(COUNTDOWN_SECONDS);
    }
  }, [previewUrl, countdown, cancelled, hasError]);

  // Run the countdown timer
  const isCountingDown = countdown !== null && countdown > 0;
  useEffect(() => {
    if (!isCountingDown) return;

    timerRef.current = setInterval(() => {
      setCountdown((prev) => (prev !== null ? prev - 1 : null));
    }, 1000);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [isCountingDown]);

  // Navigate when countdown reaches 0
  useEffect(() => {
    if (countdown === 0) {
      router.push(`/job/${jobId}/preview`);
    }
  }, [countdown, jobId, router]);

  const handleCancelCountdown = useCallback(() => {
    setCancelled(true);
    setCountdown(null);
    if (timerRef.current) clearInterval(timerRef.current);
  }, []);

  return (
    <div className="rounded-xl border p-6 space-y-6">
      <h2 className="text-base font-semibold">작업 진행 중</h2>

      <WorkflowProgress steps={steps} logs={logs} />

      {/* Auto-navigate countdown banner */}
      {countdown !== null && countdown > 0 && (
        <div
          className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm flex items-center justify-between"
          aria-live="polite"
        >
          <p className="text-blue-800">
            편집 완료! <span className="font-bold">{countdown}초</span> 후 업로드 화면으로 이동합니다.
          </p>
          <Button variant="outline" size="sm" onClick={handleCancelCountdown}>
            이 페이지에 머무르기
          </Button>
        </div>
      )}

      {/* Manual button shown after countdown is cancelled */}
      {cancelled && previewUrl && (
        <div className="flex justify-end">
          <Button asChild size="lg">
            <Link href={`/job/${jobId}/preview`}>
              편집 영상 확인하기
              <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
        </div>
      )}

      {allDone && (
        <div className="space-y-3">
          {youtubeUrl && (
            <div className="rounded-xl border border-green-200 bg-green-50 p-4 text-sm space-y-1">
              <p className="font-medium text-green-800">YouTube 업로드 완료</p>
              <a
                href={youtubeUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="text-blue-600 hover:underline break-all text-xs"
              >
                {youtubeUrl}
              </a>
            </div>
          )}
          {/* Only show manual button if previewUrl-based countdown/cancel UI is not already handling it */}
          {!previewUrl && (
            <div className="flex justify-end">
              <Button asChild size="lg">
                <Link href={`/job/${jobId}/preview`}>
                  편집 영상 확인하기
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            </div>
          )}
        </div>
      )}

      {hasError && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive space-y-3">
          <p>
            작업 중 오류가 발생했습니다.
            {errorStep?.message && ` (${errorStep.message})`}
          </p>
          <Button variant="outline" size="sm" onClick={onComplete}>
            새 작업 시작
          </Button>
        </div>
      )}
    </div>
  );
}
