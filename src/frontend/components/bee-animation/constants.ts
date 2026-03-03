import { Search, Download, Sparkles, Scissors, Upload } from "lucide-react";
import type { LucideIcon } from "lucide-react";

export interface FlowerStep {
  index: number;
  label: string;
  icon: LucideIcon;
  stepId: string;
}

export const PIPELINE_STEPS: FlowerStep[] = [
  { index: 0, label: "검색",   icon: Search,    stepId: "search"    },
  { index: 1, label: "다운로드", icon: Download,  stepId: "download"  },
  { index: 2, label: "AI 요약", icon: Sparkles,  stepId: "summarize" },
  { index: 3, label: "편집",   icon: Scissors,  stepId: "edit"      },
  { index: 4, label: "업로드",  icon: Upload,    stepId: "upload"    },
];
