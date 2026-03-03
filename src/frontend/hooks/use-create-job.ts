"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { apiClient } from "@/lib/api-client";
import type { JobParams } from "@/types";

export function useCreateJob(options?: {
  onSuccess?: (jobId: string) => void;
  onError?: (message: string) => void;
}) {
  const router = useRouter();

  return useMutation({
    mutationFn: (params: JobParams) => apiClient.createJob(params),
    onSuccess: ({ id }) => {
      if (options?.onSuccess) {
        options.onSuccess(id);
      } else {
        router.push(`/job/${id}`);
      }
    },
    onError: (err: Error) => {
      const message = err.message || "작업 생성에 실패했습니다.";
      if (options?.onError) {
        options.onError(message);
      } else {
        console.error("[useCreateJob]", err);
        alert(`오류: ${message}`);
      }
    },
  });
}
