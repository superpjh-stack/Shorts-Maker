import { ShortsCard } from "@/components/shorts-card";
import { Skeleton } from "@/components/ui/skeleton";
import type { ShortsVideo } from "@/types";

interface ShortsGridProps {
  videos: ShortsVideo[];
  expectedCount?: number;
}

export function ShortsGrid({ videos, expectedCount = 10 }: ShortsGridProps) {
  if (videos.length === 0) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {Array.from({ length: expectedCount }).map((_, i) => (
          <div key={i} className="rounded-xl border p-4 space-y-3">
            <div className="flex gap-3">
              <Skeleton className="w-20 h-14 rounded-md flex-shrink-0" />
              <div className="flex-1 space-y-2">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-3 w-2/3" />
                <Skeleton className="h-3 w-1/3" />
              </div>
            </div>
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      {videos.map((video) => (
        <ShortsCard key={video.id} video={video} />
      ))}
    </div>
  );
}
