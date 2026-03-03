"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Loader2, Upload, X, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import type { UploadData } from "@/types";

const schema = z.object({
  title: z.string().min(1, "제목을 입력해 주세요").max(100, "제목은 100자 이내로 입력해 주세요"),
  description: z.string().max(5000, "설명은 5000자 이내로 입력해 주세요"),
  visibility: z.enum(["public", "private", "scheduled"]),
});

type FormValues = z.infer<typeof schema>;

interface UploadFormProps {
  initialData: {
    title: string;
    description: string;
    tags: string[];
  };
  onUpload: (data: UploadData) => Promise<void>;
  isUploading?: boolean;
}

export function UploadForm({
  initialData,
  onUpload,
  isUploading = false,
}: UploadFormProps) {
  const [tags, setTags] = useState<string[]>(initialData.tags);
  const [tagInput, setTagInput] = useState("");

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      title: initialData.title,
      description: initialData.description,
      visibility: "public",
    },
  });

  const addTag = () => {
    const t = tagInput.trim();
    if (t && !tags.includes(t)) {
      setTags([...tags, t]);
    }
    setTagInput("");
  };

  const removeTag = (tag: string) => {
    setTags(tags.filter((t) => t !== tag));
  };

  const handleFormSubmit = async (data: FormValues) => {
    await onUpload({ ...data, tags });
  };

  return (
    <form onSubmit={handleSubmit(handleFormSubmit)} className="space-y-5">
      <div>
        <h2 className="font-semibold text-base">YouTube 업로드 설정</h2>
        <Separator className="mt-2" />
      </div>

      {/* 제목 */}
      <div className="space-y-1.5">
        <Label htmlFor="title">제목</Label>
        <Input
          id="title"
          {...register("title")}
          disabled={isUploading}
          placeholder="영상 제목"
        />
        {errors.title && (
          <p className="text-destructive text-xs">{errors.title.message}</p>
        )}
      </div>

      {/* 설명 */}
      <div className="space-y-1.5">
        <Label htmlFor="description">설명</Label>
        <Textarea
          id="description"
          {...register("description")}
          disabled={isUploading}
          rows={5}
          placeholder="영상 설명"
          className="resize-none"
        />
        {errors.description && (
          <p className="text-destructive text-xs">{errors.description.message}</p>
        )}
      </div>

      {/* 태그 */}
      <div className="space-y-2">
        <Label>태그</Label>
        <div className="flex flex-wrap gap-1.5 min-h-[32px]">
          {tags.map((tag) => (
            <Badge key={tag} variant="secondary" className="gap-1 pr-1">
              {tag}
              <button
                type="button"
                onClick={() => removeTag(tag)}
                disabled={isUploading}
                className="rounded-full hover:bg-muted"
              >
                <X className="h-3 w-3" />
              </button>
            </Badge>
          ))}
        </div>
        <div className="flex gap-2">
          <Input
            value={tagInput}
            onChange={(e) => setTagInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addTag();
              }
            }}
            placeholder="태그 추가 후 Enter"
            disabled={isUploading}
            className="text-sm"
          />
          <Button
            type="button"
            variant="outline"
            size="icon"
            onClick={addTag}
            disabled={isUploading || !tagInput.trim()}
          >
            <Plus className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* 공개 설정 */}
      <div className="space-y-2">
        <Label>공개 설정</Label>
        <div className="flex gap-4">
          {(
            [
              { value: "public", label: "공개" },
              { value: "private", label: "비공개" },
              { value: "scheduled", label: "예약" },
            ] as const
          ).map((opt) => (
            <label key={opt.value} className="flex items-center gap-1.5 cursor-pointer">
              <input
                type="radio"
                value={opt.value}
                {...register("visibility")}
                disabled={isUploading}
                className="accent-primary"
              />
              <span className="text-sm">{opt.label}</span>
            </label>
          ))}
        </div>
      </div>

      <Button
        type="submit"
        className="w-full bg-gradient-brand text-white border-0 hover:opacity-90 transition-opacity"
        size="lg"
        disabled={isUploading}
      >
        {isUploading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            업로드 중...
          </>
        ) : (
          <>
            <Upload className="h-4 w-4" />
            YouTube에 업로드
          </>
        )}
      </Button>
    </form>
  );
}
