"use client";

import { useState } from "react";
import Image from "next/image";
import { ChevronDown, ChevronUp, ExternalLink, Eye, Sparkles, ThumbsUp } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCount } from "@/lib/utils";
import type { ShortsVideo } from "@/types";

interface ShortsCardProps {
  video: ShortsVideo;
}

export function ShortsCard({ video }: ShortsCardProps) {
  const [summaryOpen, setSummaryOpen] = useState(false);

  return (
    <Card className="overflow-hidden">
      <CardContent className="p-4 space-y-3">
        {/* 썸네일 + 메타 */}
        <div className="flex gap-3">
          <div className="relative w-20 h-14 flex-shrink-0 rounded-md overflow-hidden bg-muted">
            <Image
              src={video.thumbnailUrl}
              alt={video.title}
              fill
              className="object-cover"
              sizes="80px"
            />
          </div>

          <div className="flex-1 min-w-0 space-y-1">
            <p className="text-sm font-medium leading-tight line-clamp-2">
              {video.title}
            </p>
            <p className="text-xs text-muted-foreground">{video.channelName}</p>
            <div className="flex items-center gap-3 text-xs text-muted-foreground">
              <span className="flex items-center gap-1">
                <Eye className="h-3 w-3" />
                {formatCount(video.viewCount)}
              </span>
              <span className="flex items-center gap-1">
                <ThumbsUp className="h-3 w-3" />
                {formatCount(video.likeCount)}
              </span>
            </div>
          </div>
        </div>

        {/* 키워드 뱃지 */}
        {video.keywords && video.keywords.length > 0 ? (
          <div className="flex flex-wrap gap-1.5">
            {video.keywords.map((kw, i) => (
              <span
                key={kw}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-blue-50 text-blue-700 border border-blue-200"
                style={{
                  animation: `kwFadeUp 0.35s ease both`,
                  animationDelay: `${i * 80}ms`,
                }}
              >
                <Sparkles className="h-2.5 w-2.5" />
                {kw}
              </span>
            ))}
          </div>
        ) : video.summary !== undefined ? null : (
          // 아직 AI 분석 중 — 키워드 추출 중 스켈레톤
          <div className="flex items-center gap-1.5">
            <Sparkles className="h-3 w-3 text-muted-foreground animate-pulse" />
            <div className="flex gap-1">
              {[40, 56, 44].map((w, i) => (
                <Skeleton key={i} className="h-5 rounded-full" style={{ width: `${w}px` }} />
              ))}
            </div>
          </div>
        )}

        {/* AI 요약 아코디언 */}
        {video.summary ? (
          <div className="border rounded-md overflow-hidden">
            <button
              onClick={() => setSummaryOpen((v) => !v)}
              className="w-full flex items-center justify-between px-3 py-2 text-xs font-medium bg-muted/50 hover:bg-muted transition-colors"
            >
              <span className="flex items-center gap-1.5">
                <Badge variant="secondary" className="text-[10px] px-1.5 py-0">
                  AI 요약
                </Badge>
              </span>
              {summaryOpen ? (
                <ChevronUp className="h-3.5 w-3.5 text-muted-foreground" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5 text-muted-foreground" />
              )}
            </button>
            {summaryOpen && (
              <div className="px-3 py-2 text-xs text-muted-foreground leading-relaxed">
                {video.summary}
              </div>
            )}
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <Skeleton className="h-5 w-16" />
            <Skeleton className="h-3 flex-1" />
          </div>
        )}

        {/* 원본 링크 */}
        <div className="flex justify-end">
          {video.url && !video.url.includes("mock_") ? (
            <a
              href={video.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 h-7 px-2 rounded-md text-xs text-muted-foreground hover:text-foreground hover:bg-accent transition-colors"
            >
              <ExternalLink className="h-3 w-3" />
              원본 보기
            </a>
          ) : (
            <span
              className="inline-flex items-center gap-1 h-7 px-2 rounded-md text-xs text-muted-foreground/40 cursor-not-allowed"
              title="시뮬레이션 모드에서는 실제 영상이 없습니다"
            >
              <ExternalLink className="h-3 w-3" />
              원본 보기
            </span>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
