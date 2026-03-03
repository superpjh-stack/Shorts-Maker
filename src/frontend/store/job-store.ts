import { create } from "zustand";
import type { JobData, RemixPhaseTime, SSEEvent, ShortsVideo, WorkflowStep } from "@/types";
import { DEFAULT_STEPS } from "@/types";

function defaultJobData(): JobData {
  return {
    steps: DEFAULT_STEPS.map((s) => ({ ...s })),
    logs: [],
    videos: [],
  };
}

// Stable fallback reference — same object on every call so useSyncExternalStore
// doesn't see a new snapshot on each render when the job isn't in the store yet.
const EMPTY_JOB_DATA: JobData = defaultJobData();

function applyEvent(data: JobData, event: SSEEvent): JobData {
  switch (event.type) {
    case "step_update": {
      const steps: WorkflowStep[] = data.steps.map((s) =>
        s.id === event.step.id ? { ...event.step } : s
      );
      return { ...data, steps, lastEvent: event };
    }

    case "log": {
      const line = `${event.timestamp}  ${event.message}`;
      return { ...data, logs: [...data.logs, line], lastEvent: event };
    }

    case "shorts_collected": {
      return { ...data, videos: event.videos, lastEvent: event };
    }

    case "summary_done": {
      const videos: ShortsVideo[] = data.videos.map((v) =>
        v.id === event.videoId ? { ...v, summary: event.summary } : v
      );
      return { ...data, videos, lastEvent: event };
    }

    case "keywords_done": {
      const videos: ShortsVideo[] = data.videos.map((v) =>
        v.id === event.videoId ? { ...v, keywords: event.keywords } : v
      );
      return { ...data, videos, lastEvent: event };
    }

    case "edit_done": {
      return { ...data, previewUrl: event.previewUrl, lastEvent: event };
    }

    case "upload_done": {
      return { ...data, youtubeUrl: event.youtubeUrl, lastEvent: event };
    }

    case "error": {
      const errorLog = `[오류] ${event.step}: ${event.message}`;
      const steps: WorkflowStep[] = data.steps.map((s) =>
        s.id === event.step ? { ...s, status: "error", message: event.message } : s
      );
      return { ...data, steps, logs: [...data.logs, errorLog], lastEvent: event };
    }

    case "remix_cache_hit": {
      return {
        ...data,
        remixCache: { cachedCount: event.cachedCount, totalCount: event.totalCount },
        lastEvent: event,
      };
    }

    case "remix_progress": {
      const newPhase: RemixPhaseTime = { phase: event.phase, elapsedSec: event.elapsedSec };
      const existing = data.remixPhases ?? [];
      const updated = [...existing.filter((p) => p.phase !== event.phase), newPhase];
      return { ...data, remixPhases: updated, lastEvent: event };
    }

    default:
      return data;
  }
}

interface JobState {
  jobs: Record<string, JobData>;
  initJob: (jobId: string) => void;
  updateJob: (jobId: string, event: SSEEvent) => void;
  setConnectionError: (jobId: string, hasError: boolean) => void;
  getJob: (jobId: string) => JobData;
}

export const useJobStore = create<JobState>((set, get) => ({
  jobs: {},

  initJob: (jobId: string) => {
    set((state) => {
      if (state.jobs[jobId]) return state;
      return {
        jobs: { ...state.jobs, [jobId]: defaultJobData() },
      };
    });
  },

  updateJob: (jobId: string, event: SSEEvent) => {
    set((state) => {
      const current = state.jobs[jobId] ?? defaultJobData();
      return {
        jobs: { ...state.jobs, [jobId]: applyEvent(current, event) },
      };
    });
  },

  setConnectionError: (jobId: string, hasError: boolean) => {
    set((state) => {
      const current = state.jobs[jobId] ?? defaultJobData();
      return {
        jobs: { ...state.jobs, [jobId]: { ...current, connectionError: hasError } },
      };
    });
  },

  getJob: (jobId: string) => {
    return get().jobs[jobId] ?? EMPTY_JOB_DATA;
  },
}));
