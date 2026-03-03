import type {
  CreateJobResponse,
  HistoryItem,
  JobDetailResponse,
  JobParams,
  UploadData,
} from "@/types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
    ...options,
  });

  if (!res.ok) {
    const text = await res.text().catch(() => "Unknown error");
    throw new ApiError(res.status, text);
  }

  // 204 No Content (e.g., DELETE) has no body — skip JSON parsing
  if (res.status === 204 || res.headers.get("content-length") === "0") {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

export const apiClient = {
  // ─── Jobs ─────────────────────────────────────────────────────────────────

  createJob(params: JobParams): Promise<CreateJobResponse> {
    return request<CreateJobResponse>("/api/jobs", {
      method: "POST",
      body: JSON.stringify({
        keyword: params.keyword,
        video_count: params.videoCount,
        language: params.language,
        max_duration: params.maxDuration,
        sort_by: params.sortBy,
        published_within: params.publishedWithin,
      }),
    });
  },

  createRemixJob(params: JobParams): Promise<CreateJobResponse> {
    return request<CreateJobResponse>("/api/jobs/remix", {
      method: "POST",
      body: JSON.stringify({
        keyword: params.keyword,
        auto_upload: params.autoUpload ?? false,
      }),
    });
  },

  getJob(jobId: string): Promise<JobDetailResponse> {
    return request<JobDetailResponse>(`/api/jobs/${jobId}`);
  },

  deleteJob(jobId: string): Promise<void> {
    return request<void>(`/api/jobs/${jobId}`, { method: "DELETE" });
  },

  uploadJob(jobId: string, data: UploadData): Promise<{ youtubeUrl: string }> {
    return request<{ youtubeUrl: string }>(`/api/jobs/${jobId}/upload`, {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  // ─── History ──────────────────────────────────────────────────────────────

  getHistory(): Promise<HistoryItem[]> {
    return request<HistoryItem[]>("/api/history");
  },

  // ─── Recent Jobs (메인 페이지용) ──────────────────────────────────────────

  getRecentJobs(): Promise<JobDetailResponse[]> {
    return request<JobDetailResponse[]>("/api/jobs?limit=10");
  },
};
