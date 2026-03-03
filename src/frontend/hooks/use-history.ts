"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/lib/api-client";

export function useHistory() {
  return useQuery({
    queryKey: ["history"],
    queryFn: () => apiClient.getHistory(),
  });
}

export function useRecentJobs() {
  return useQuery({
    queryKey: ["recent-jobs"],
    queryFn: () => apiClient.getRecentJobs(),
    refetchInterval: 5000, // 5초마다 폴링 (메인 페이지)
  });
}

export function useDeleteJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => apiClient.deleteJob(jobId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["recent-jobs"] });
      void queryClient.invalidateQueries({ queryKey: ["history"] });
    },
  });
}
