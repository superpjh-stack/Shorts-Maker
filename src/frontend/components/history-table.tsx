import Link from "next/link";
import Image from "next/image";
import { ExternalLink, Eye } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCount, formatDate } from "@/lib/utils";
import type { HistoryItem } from "@/types";

interface HistoryTableProps {
  items: HistoryItem[];
  isLoading?: boolean;
}

export function HistoryTable({ items, isLoading = false }: HistoryTableProps) {
  if (isLoading) {
    return (
      <div className="rounded-xl border overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 border-b">
            <tr>
              <th className="text-left px-4 py-3 font-medium">영상</th>
              <th className="text-left px-4 py-3 font-medium">업로드 일시</th>
              <th className="text-right px-4 py-3 font-medium">조회수</th>
              <th className="text-left px-4 py-3 font-medium">상태</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody>
            {Array.from({ length: 5 }).map((_, i) => (
              <tr key={i} className="border-b last:border-0">
                <td className="px-4 py-3">
                  <div className="flex items-center gap-3">
                    <Skeleton className="w-16 h-10 rounded flex-shrink-0" />
                    <Skeleton className="h-4 w-40" />
                  </div>
                </td>
                <td className="px-4 py-3"><Skeleton className="h-4 w-32" /></td>
                <td className="px-4 py-3 text-right"><Skeleton className="h-4 w-16 ml-auto" /></td>
                <td className="px-4 py-3"><Skeleton className="h-5 w-12" /></td>
                <td className="px-4 py-3"><Skeleton className="h-7 w-20" /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="rounded-xl border py-16 text-center text-sm text-muted-foreground">
        업로드 이력이 없습니다.
      </div>
    );
  }

  return (
    <div className="rounded-xl border overflow-hidden">
      <table className="w-full text-sm">
        <thead className="bg-muted/50 border-b">
          <tr>
            <th className="text-left px-4 py-3 font-medium">영상</th>
            <th className="text-left px-4 py-3 font-medium">업로드 일시</th>
            <th className="text-right px-4 py-3 font-medium">조회수</th>
            <th className="text-left px-4 py-3 font-medium">상태</th>
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id} className="border-b last:border-0 hover:bg-muted/30 transition-colors">
              <td className="px-4 py-3">
                <div className="flex items-center gap-3">
                  <div className="relative w-16 h-10 rounded overflow-hidden flex-shrink-0 bg-muted">
                    {item.thumbnailUrl ? (
                      <Image
                        src={item.thumbnailUrl}
                        alt={item.title}
                        fill
                        className="object-cover"
                        sizes="64px"
                      />
                    ) : null}
                  </div>
                  <div className="min-w-0">
                    <p className="font-medium truncate max-w-[200px]">{item.title}</p>
                    <p className="text-xs text-muted-foreground truncate max-w-[200px]">{item.keyword}</p>
                  </div>
                </div>
              </td>
              <td className="px-4 py-3 text-muted-foreground whitespace-nowrap">
                {formatDate(item.uploadedAt)}
              </td>
              <td className="px-4 py-3 text-right">
                <span className="flex items-center justify-end gap-1 text-muted-foreground">
                  <Eye className="h-3.5 w-3.5" />
                  {formatCount(item.viewCount)}
                </span>
              </td>
              <td className="px-4 py-3">
                {item.status === "uploaded" ? (
                  <Badge className="bg-green-100 text-green-700 border-0">업로드됨</Badge>
                ) : (
                  <Badge variant="destructive">실패</Badge>
                )}
              </td>
              <td className="px-4 py-3">
                <Button variant="ghost" size="sm" className="h-7 text-xs" asChild>
                  <Link href={item.youtubeUrl} target="_blank" rel="noopener noreferrer">
                    <ExternalLink className="h-3 w-3" />
                    YouTube
                  </Link>
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
