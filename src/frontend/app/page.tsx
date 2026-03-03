"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { KeywordInput } from "@/components/keyword-input";
import { JobList } from "@/components/job-list";
import { InlineProgressPanel } from "@/components/inline-progress-panel";
import { useCreateJob } from "@/hooks/use-create-job";
import { useDeleteJob, useRecentJobs } from "@/hooks/use-history";

const SOCIAL_PROOF = [
  { icon: "\u26A1", label: "평균 처리 시간", value: "3분" },
  { icon: "\uD83D\uDCF9", label: "최대 수집", value: "20개" },
  { icon: "\uD83E\uDD16", label: "AI 요약", value: "자동 생성" },
];

const pageVariants = {
  initial: { opacity: 0, y: 16 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" as const } },
};

export default function HomePage() {
  const [activeJobId, setActiveJobId] = useState<string | null>(null);

  const { mutate: createJob, isPending } = useCreateJob({
    onSuccess: (id) => setActiveJobId(id),
  });
  const { data: recentJobs = [], isLoading } = useRecentJobs();
  const { mutate: deleteJob } = useDeleteJob();
  const [deletingId, setDeletingId] = useState<string | undefined>();

  const handleDelete = (jobId: string) => {
    setDeletingId(jobId);
    deleteJob(jobId, { onSettled: () => setDeletingId(undefined) });
  };

  return (
    <motion.div
      className="space-y-16"
      variants={pageVariants}
      initial="initial"
      animate="animate"
    >
      {activeJobId ? (
        <InlineProgressPanel
          jobId={activeJobId}
          onComplete={() => setActiveJobId(null)}
        />
      ) : (
        <>
          {/* Hero Section */}
          <section className="pt-16 pb-8 text-center space-y-8">
            <h1 className="text-4xl md:text-6xl font-extrabold tracking-tight">
              <span className="text-gradient-brand">YouTube Shorts</span> 자동화
            </h1>
            <p className="text-muted-foreground text-lg max-w-md mx-auto">
              AI가 검색부터 업로드까지 한 번에
            </p>
            <KeywordInput onSubmit={createJob} isLoading={isPending} />

            {/* Social Proof */}
            <div className="grid grid-cols-3 gap-4 max-w-lg mx-auto pt-4">
              {SOCIAL_PROOF.map((stat) => (
                <div key={stat.label} className="text-center space-y-1">
                  <div className="text-2xl">{stat.icon}</div>
                  <p className="font-bold text-sm">{stat.value}</p>
                  <p className="text-xs text-muted-foreground">{stat.label}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Recent Jobs */}
          <section>
            <h2 className="text-base font-semibold mb-4 text-muted-foreground uppercase tracking-wide">
              최근 작업
            </h2>
            <JobList
              jobs={recentJobs}
              isLoading={isLoading}
              onDelete={handleDelete}
              deletingId={deletingId}
              onSuggest={createJob}
            />
          </section>
        </>
      )}
    </motion.div>
  );
}
