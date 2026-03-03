"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Loader2, Search, ChevronDown, ChevronUp, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { JobParams } from "@/types";

const schema = z.object({
  keyword: z.string().min(1, "키워드를 입력해 주세요"),
  videoCount: z.number().int().min(1).max(20),
  language: z.string().min(1),
  maxDuration: z.number().int().min(15).max(180),
  sortBy: z.enum(["relevance", "date", "viewCount"]),
  publishedWithin: z.enum(["", "week", "month", "year"]),
  autoUpload: z.boolean(),
});

type FormValues = z.infer<typeof schema>;

const EXAMPLE_CHIPS = ["2025 AI 트렌드", "K-pop 하이라이트", "코딩 팁"];

interface KeywordInputProps {
  onSubmit: (params: JobParams) => void;
  isLoading?: boolean;
}

export function KeywordInput({ onSubmit, isLoading = false }: KeywordInputProps) {
  const [showOptions, setShowOptions] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      keyword: "",
      videoCount: 10,
      language: "ko",
      maxDuration: 60,
      sortBy: "date",
      publishedWithin: "month",
      autoUpload: false,
    },
  });

  const handleFormSubmit = (data: FormValues) => {
    onSubmit(data);
  };

  return (
    <div className="w-full max-w-2xl mx-auto space-y-4">
      <form onSubmit={handleSubmit(handleFormSubmit)} className="space-y-4">
        {/* Main input with inline button */}
        <div className="relative flex items-center rounded-2xl border bg-background shadow-lg focus-within:ring-2 focus-within:ring-brand-from/50 transition-all duration-200">
          <Search className="absolute left-4 h-5 w-5 text-muted-foreground pointer-events-none" />
          <input
            className="flex-1 h-16 pl-12 pr-4 bg-transparent text-base placeholder:text-muted-foreground/60 outline-none rounded-2xl"
            placeholder="키워드를 입력하세요... (예: AI 트렌드, K-POP)"
            {...register("keyword")}
            disabled={isLoading}
          />
          <div className="pr-2">
            <Button
              type="submit"
              size="lg"
              disabled={isLoading}
              className="bg-gradient-brand text-white border-0 h-12 px-6 hover:opacity-90 transition-opacity"
            >
              {isLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <>Shorts 만들기</>
              )}
            </Button>
          </div>
        </div>
        {errors.keyword && (
          <p className="text-destructive text-xs">{errors.keyword.message}</p>
        )}

        {/* Example keyword chips */}
        <div className="flex gap-2 flex-wrap">
          {EXAMPLE_CHIPS.map((chip) => (
            <button
              key={chip}
              type="button"
              onClick={() => setValue("keyword", chip)}
              className="px-3 py-1 rounded-full text-sm border hover:border-brand-from hover:text-brand-from transition-colors"
            >
              {chip}
            </button>
          ))}
        </div>

        {/* Advanced options toggle */}
        <button
          type="button"
          onClick={() => setShowOptions((v) => !v)}
          className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground transition-colors"
        >
          {showOptions ? (
            <ChevronUp className="h-4 w-4" />
          ) : (
            <ChevronDown className="h-4 w-4" />
          )}
          고급 옵션
        </button>

        {/* 자동 업로드 옵션 */}
        <div className="flex items-center gap-2">
          <input
            type="checkbox"
            id="autoUpload"
            checked={watch("autoUpload")}
            onChange={(e) => setValue("autoUpload", e.target.checked)}
            disabled={isLoading}
            className="h-4 w-4 rounded border-input"
          />
          <Label htmlFor="autoUpload" className="text-sm flex items-center gap-1.5 cursor-pointer select-none">
            <Upload className="h-3.5 w-3.5" />
            편집 완료 후 YouTube에 자동 업로드 (private)
          </Label>
        </div>

        {showOptions && (
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-4 rounded-xl border bg-muted/30">
            <div className="space-y-1.5">
              <Label htmlFor="sortBy" className="text-xs">
                정렬 기준
              </Label>
              <Select
                defaultValue="date"
                onValueChange={(v) =>
                  setValue("sortBy", v as "relevance" | "date" | "viewCount")
                }
                disabled={isLoading}
              >
                <SelectTrigger id="sortBy">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="date">최신순</SelectItem>
                  <SelectItem value="relevance">관련성</SelectItem>
                  <SelectItem value="viewCount">조회수순</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="publishedWithin" className="text-xs">
                게시 기간
              </Label>
              <Select
                defaultValue="month"
                onValueChange={(v) =>
                  setValue(
                    "publishedWithin",
                    (v === "all" ? "" : v) as "" | "week" | "month" | "year"
                  )
                }
                disabled={isLoading}
              >
                <SelectTrigger id="publishedWithin">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="week">1주일 이내</SelectItem>
                  <SelectItem value="month">1달 이내</SelectItem>
                  <SelectItem value="year">1년 이내</SelectItem>
                  <SelectItem value="all">전체 기간</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="videoCount" className="text-xs">
                영상 수
              </Label>
              <Select
                defaultValue="10"
                onValueChange={(v) => setValue("videoCount", parseInt(v))}
                disabled={isLoading}
              >
                <SelectTrigger id="videoCount">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {[5, 10, 15, 20].map((n) => (
                    <SelectItem key={n} value={String(n)}>
                      {n}개
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="language" className="text-xs">
                언어
              </Label>
              <Select
                defaultValue="ko"
                onValueChange={(v) => setValue("language", v)}
                disabled={isLoading}
              >
                <SelectTrigger id="language">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ko">한국어</SelectItem>
                  <SelectItem value="en">English</SelectItem>
                  <SelectItem value="ja">日本語</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="maxDuration" className="text-xs">
                최대 길이
              </Label>
              <Select
                defaultValue="60"
                onValueChange={(v) => setValue("maxDuration", parseInt(v))}
                disabled={isLoading}
              >
                <SelectTrigger id="maxDuration">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="30">30초</SelectItem>
                  <SelectItem value="60">60초</SelectItem>
                  <SelectItem value="90">90초</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        )}
      </form>
    </div>
  );
}
