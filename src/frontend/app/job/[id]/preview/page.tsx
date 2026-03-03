"use client";

import { use, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Youtube } from "lucide-react";
import { motion } from "framer-motion";
import { VideoPreview } from "@/components/video-preview";
import { UploadForm } from "@/components/upload-form";
import { ShortsGrid } from "@/components/shorts-grid";
import { useJobStore } from "@/store/job-store";
import { useJobStream } from "@/hooks/use-job-stream";
import { apiClient } from "@/lib/api-client";
import { toast } from "@/hooks/use-toast";
import type { UploadData } from "@/types";

interface PageProps {
  params: Promise<{ id: string }>;
}

export default function PreviewPage({ params }: PageProps) {
  const { id: jobId } = use(params);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadedUrl, setUploadedUrl] = useState<string | null>(null);

  // SSE 연결로 실시간 이벤트 수신 (edit_done 이벤트 시 previewUrl 수신)
  useJobStream(jobId);
  const jobData = useJobStore((s) => s.getJob(jobId));
  const { previewUrl: storePreviewUrl, youtubeUrl, videos } = jobData;

  // store에 previewUrl이 없으면 Next.js 프록시 경로를 fallback으로 사용
  const previewUrl = storePreviewUrl || `/api/jobs/${jobId}/preview`;

  const initialUploadData = {
    title: "자동 생성된 Shorts 제목",
    description: "이 영상은 Shorts Maker로 자동 편집되었습니다.",
    tags: ["Shorts", "자동편집", "AI"],
  };

  const handleUpload = async (data: UploadData) => {
    setIsUploading(true);
    try {
      const result = await apiClient.uploadJob(jobId, data);
      if (result.youtubeUrl) {
        setUploadedUrl(result.youtubeUrl);
        toast({ title: "업로드 완료", description: "YouTube에 성공적으로 업로드되었습니다." });
      } else {
        toast({ title: "업로드 오류", description: "YouTube URL을 받지 못했습니다. 다시 시도해 주세요.", variant: "destructive" });
      }
    } catch (err) {
      console.error("업로드 실패:", err);
      const message = err instanceof Error ? err.message : "알 수 없는 오류가 발생했습니다.";
      // FastAPI detail JSON 파싱 시도
      let detail = message;
      try {
        const parsed = JSON.parse(message);
        detail = parsed?.error ? JSON.parse(parsed.error)?.detail ?? parsed.error : message;
      } catch {
        // raw message 그대로 사용
      }
      toast({ title: "업로드 실패", description: detail, variant: "destructive" });
    } finally {
      setIsUploading(false);
    }
  };

  // Upload already done (from store or local state)
  const finalYoutubeUrl = uploadedUrl || youtubeUrl;

  // Upload complete
  if (finalYoutubeUrl) {
    return (
      <div className="max-w-md mx-auto text-center space-y-6 py-16">
        <div className="animate-glow-pulse inline-block rounded-full">
          <CheckCircle2 className="h-16 w-16 text-status-done mx-auto" />
        </div>
        <div>
          <h2 className="text-xl font-bold">업로드 완료!</h2>
          <p className="text-muted-foreground text-sm mt-1">
            YouTube에 성공적으로 업로드되었습니다.
          </p>
        </div>
        <div className="flex flex-col gap-2">
          <a
            href={finalYoutubeUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center gap-2 h-10 px-6 rounded-md bg-gradient-brand text-white text-sm font-medium hover:opacity-90 transition-opacity"
          >
            YouTube에서 보기
          </a>
          <Link
            href="/"
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            홈으로 돌아가기
          </Link>
        </div>
      </div>
    );
  }

  return (
    <motion.div
      className="space-y-6"
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
    >
      <Link
        href={`/job/${jobId}`}
        className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        진행 상태로 돌아가기
      </Link>

      <h1 className="text-xl font-bold">편집 영상 확인</h1>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 items-start">
        {/* Left: Phone mockup frame */}
        <div className="flex justify-center">
          <div className="mx-auto w-[240px] md:w-[280px]">
            <div className="relative bg-zinc-900 rounded-[2.5rem] p-3 shadow-2xl ring-1 ring-zinc-700">
              {/* Notch */}
              <div className="absolute top-4 left-1/2 -translate-x-1/2 w-20 h-5 bg-zinc-900 rounded-full z-10" />
              {/* Screen area */}
              <div className="rounded-[2rem] overflow-hidden bg-black">
                <VideoPreview
                  videoUrl={previewUrl ?? ""}
                  metadata={{
                    duration: 58,
                    resolution: "1080x1920",
                    clipCount: 10,
                  }}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Right: Upload form */}
        <div className="rounded-xl border p-6">
          <UploadForm
            initialData={initialUploadData}
            onUpload={handleUpload}
            isUploading={isUploading}
          />
        </div>
      </div>

      {/* Selected Shorts Grid */}
      {videos && videos.length > 0 && (
        <motion.div
          className="space-y-4"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, ease: "easeOut", delay: 0.15 }}
        >
          <div className="flex items-center gap-2">
            <Youtube className="h-5 w-5 text-red-500" />
            <h2 className="text-base font-semibold">
              선정된 YouTube Shorts
              <span className="ml-2 text-sm font-normal text-muted-foreground">
                ({videos.length}개)
              </span>
            </h2>
          </div>
          <ShortsGrid videos={videos} expectedCount={videos.length} />
        </motion.div>
      )}
    </motion.div>
  );
}
