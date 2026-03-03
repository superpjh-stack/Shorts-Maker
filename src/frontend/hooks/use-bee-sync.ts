"use client";

import { useEffect } from "react";
import { useJobStore } from "@/store/job-store";
import { useBeeAnimationStore } from "@/store/bee-animation-store";

const STEP_TO_INDEX: Record<string, number> = {
  search: 0,
  download: 1,
  summarize: 2,
  edit: 3,
  upload: 4,
};

export function useBeeSyncWithJobStore(jobId: string) {
  const moveBeeTo = useBeeAnimationStore((s) => s.moveBeeTo);
  const setBeeState = useBeeAnimationStore((s) => s.setBeeState);
  const setFlowerDone = useBeeAnimationStore((s) => s.setFlowerDone);
  const setFlowerError = useBeeAnimationStore((s) => s.setFlowerError);

  useEffect(() => {
    let prevEvent = useJobStore.getState().jobs[jobId]?.lastEvent;

    return useJobStore.subscribe((state) => {
      const lastEvent = state.jobs[jobId]?.lastEvent;
      if (lastEvent === prevEvent) return;
      prevEvent = lastEvent;
      if (!lastEvent) return;

      switch (lastEvent.type) {
        case "step_update": {
          const idx = STEP_TO_INDEX[lastEvent.step.id];
          if (idx === undefined) break;
          if (lastEvent.step.status === "running") moveBeeTo(jobId, idx);
          if (lastEvent.step.status === "done") setFlowerDone(jobId, idx);
          break;
        }
        case "shorts_collected":
          setFlowerDone(jobId, 0);
          break;
        case "edit_done":
          setFlowerDone(jobId, 3);
          break;
        case "upload_done":
          setFlowerDone(jobId, 4);
          setBeeState(jobId, "dancing");
          break;
        case "error": {
          const idx = STEP_TO_INDEX[lastEvent.step] ?? 0;
          setFlowerError(jobId, idx, lastEvent.message);
          break;
        }
      }
    });
  }, [jobId, moveBeeTo, setBeeState, setFlowerDone, setFlowerError]);
}
