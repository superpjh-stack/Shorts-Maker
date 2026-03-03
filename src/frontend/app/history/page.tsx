"use client";

import { useState, useMemo } from "react";
import { History, Search } from "lucide-react";
import { motion } from "framer-motion";
import { HistoryTable } from "@/components/history-table";
import { useHistory } from "@/hooks/use-history";
import { cn } from "@/lib/utils";

type Filter = "all" | "uploaded" | "failed";

const FILTERS: { value: Filter; label: string }[] = [
  { value: "all", label: "전체" },
  { value: "uploaded", label: "완료" },
  { value: "failed", label: "오류" },
];

const pageVariants = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.3, ease: "easeOut" as const } },
};

export default function HistoryPage() {
  const { data: items = [], isLoading } = useHistory();
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");

  const filtered = useMemo(() => {
    let result = items;
    if (filter !== "all") {
      result = result.filter((item) => item.status === filter);
    }
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      result = result.filter(
        (item) =>
          item.keyword.toLowerCase().includes(q) ||
          item.title.toLowerCase().includes(q)
      );
    }
    return result;
  }, [items, filter, search]);

  return (
    <motion.div
      className="space-y-6"
      variants={pageVariants}
      initial="initial"
      animate="animate"
    >
      <div className="flex items-center gap-2">
        <History className="h-5 w-5" />
        <h1 className="text-xl font-bold">업로드 이력</h1>
        {!isLoading && (
          <span className="text-sm text-muted-foreground">
            ({filtered.length}개)
          </span>
        )}
      </div>

      {/* Filter chips + search */}
      <div className="flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
        <div className="flex gap-2">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => setFilter(f.value)}
              className={cn(
                "px-3 py-1 rounded-full text-sm border transition-colors",
                filter === f.value
                  ? "bg-gradient-brand text-white border-transparent"
                  : "hover:border-brand-from hover:text-brand-from"
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="키워드 검색..."
            className="h-9 pl-9 pr-3 rounded-lg border bg-background text-sm placeholder:text-muted-foreground/60 outline-none focus:ring-2 focus:ring-brand-from/50 transition-all w-full sm:w-56"
          />
        </div>
      </div>

      <HistoryTable items={filtered} isLoading={isLoading} />
    </motion.div>
  );
}
