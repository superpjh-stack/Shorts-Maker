"use client";

import { useEffect } from "react";
import { useJobStore } from "@/store/job-store";
import type { SSEEvent } from "@/types";

export function useJobStream(jobId: string) {
  const initJob = useJobStore((s) => s.initJob);
  const updateJob = useJobStore((s) => s.updateJob);
  const setConnectionError = useJobStore((s) => s.setConnectionError);

  useEffect(() => {
    initJob(jobId);

    const es = new EventSource(`/api/jobs/${jobId}/stream`);

    es.onmessage = (e: MessageEvent) => {
      try {
        const event = JSON.parse(e.data as string) as SSEEvent;
        setConnectionError(jobId, false);
        updateJob(jobId, event);
      } catch {
        console.error("SSE 파싱 오류:", e.data);
      }
    };

    es.onerror = () => {
      console.warn(`[SSE] job ${jobId} 연결 오류, 재시도 중...`);
      setConnectionError(jobId, true);
    };

    return () => {
      es.close();
    };
  }, [jobId, initJob, updateJob, setConnectionError]);
}
