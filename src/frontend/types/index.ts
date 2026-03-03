// ─── 워크플로우 단계 ─────────────────────────────────────────────────────────

export type StepId = "search" | "download" | "summarize" | "edit" | "upload";
export type StepStatus = "pending" | "running" | "done" | "error";

export interface WorkflowStep {
  id: StepId;
  label: string;
  status: StepStatus;
  progress?: number; // 0-100, running 상태일 때
  message?: string;
}

// ─── 수집된 Shorts 영상 ───────────────────────────────────────────────────────

export interface ShortsVideo {
  id: string;
  title: string;
  channelName: string;
  thumbnailUrl: string;
  viewCount: number;
  likeCount: number;
  url: string;
  summary?: string;   // AI 요약 완료 후 채워짐
  keywords?: string[]; // 키워드 추출 완료 후 채워짐
}

// ─── SSE 이벤트 타입 ──────────────────────────────────────────────────────────

export type SSEEvent =
  | { type: "step_update"; step: WorkflowStep }
  | { type: "log"; message: string; timestamp: string }
  | { type: "shorts_collected"; videos: ShortsVideo[] }
  | { type: "summary_done"; videoId: string; summary: string }
  | { type: "keywords_done"; videoId: string; keywords: string[] }
  | { type: "edit_done"; previewUrl: string }
  | { type: "upload_done"; youtubeUrl: string }
  | { type: "error"; step: string; message: string }
  | { type: "remix_cache_hit"; cachedCount: number; totalCount: number; timestamp: string }
  | { type: "remix_progress"; phase: string; elapsedSec: number; timestamp: string };

// ─── Remix 전용 상태 ─────────────────────────────────────────────────────────

export interface RemixCacheStatus {
  cachedCount: number;
  totalCount: number;
}

export interface RemixPhaseTime {
  phase: string;
  elapsedSec: number;
}

// ─── Job 데이터 ───────────────────────────────────────────────────────────────

export interface JobData {
  steps: WorkflowStep[];
  logs: string[];
  videos: ShortsVideo[];
  previewUrl?: string;
  youtubeUrl?: string;
  lastEvent?: SSEEvent;
  connectionError?: boolean;
  remixCache?: RemixCacheStatus;
  remixPhases?: RemixPhaseTime[];
}

// ─── Job 생성 파라미터 ────────────────────────────────────────────────────────

export interface JobParams {
  keyword: string;
  videoCount: number;
  language: string;
  maxDuration: number;
  sortBy: "relevance" | "date" | "viewCount";
  publishedWithin: "" | "week" | "month" | "year";
  autoUpload?: boolean;
}

// ─── 업로드 데이터 ────────────────────────────────────────────────────────────

export interface UploadData {
  title: string;
  description: string;
  tags: string[];
  visibility: "public" | "private" | "scheduled";
  scheduledAt?: string; // ISO 8601
}

// ─── 이력 항목 ────────────────────────────────────────────────────────────────

export interface HistoryItem {
  id: string;
  keyword: string;
  title: string;
  youtubeUrl: string;
  thumbnailUrl: string;
  viewCount: number;
  uploadedAt: string; // ISO 8601
  status: "uploaded" | "failed" | "pending";
}

// ─── API 응답 ─────────────────────────────────────────────────────────────────

export interface CreateJobResponse {
  id: string;
  keyword: string;
  status: string;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface JobDetailResponse {
  id: string;
  keyword: string;
  status: "pending" | "running" | "done" | "completed" | "error";
  uploadMeta?: {
    title: string;
    description: string;
    tags: string[];
  };
  previewUrl?: string;
  youtubeUrl?: string;
  createdAt: string;
}

// ─── 워크플로우 기본값 ────────────────────────────────────────────────────────

export const DEFAULT_STEPS: WorkflowStep[] = [
  { id: "search", label: "검색", status: "pending" },
  { id: "download", label: "다운로드", status: "pending" },
  { id: "summarize", label: "AI 요약", status: "pending" },
  { id: "edit", label: "편집", status: "pending" },
  { id: "upload", label: "업로드", status: "pending" },
];
