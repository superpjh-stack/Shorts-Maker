"use client";

import React, { useRef, useEffect } from "react";
import type { FlowerStatus } from "@/store/bee-animation-store";
import type { BeeLayout } from "@/hooks/use-bee-layout";
import { ProgressFlower } from "./progress-flower";
import type { FlowerStep } from "./constants";

interface PipelineStageIndicatorProps {
  steps: FlowerStep[];
  flowerStatuses: FlowerStatus[];
  layout: BeeLayout;
  onRefsReady: (rects: Array<{ x: number; y: number }>) => void;
}

export function PipelineStageIndicator({
  steps,
  flowerStatuses,
  layout,
  onRefsReady,
}: PipelineStageIndicatorProps) {
  const refs = useRef<Array<HTMLDivElement | null>>([]);

  useEffect(() => {
    const rects = refs.current.map((el) => {
      if (!el) return { x: 0, y: 0 };
      const r = el.getBoundingClientRect();
      const parentEl = el.closest("[data-bee-container]");
      const parentRect = parentEl?.getBoundingClientRect() ?? { left: 0, top: 0 };
      return {
        x: r.left - parentRect.left + r.width / 2,
        y: r.top - parentRect.top + r.height / 2,
      };
    });
    onRefsReady(rects);
  });

  const containerClass =
    layout === "vertical"
      ? "flex flex-col items-center gap-3"
      : layout === "grid"
      ? "grid grid-cols-3 gap-4 justify-items-center"
      : "flex flex-row items-start justify-between gap-2";

  return (
    <div role="list" aria-label="파이프라인 진행 단계" className={`relative ${containerClass}`}>
      {steps.map((step, i) => (
        <React.Fragment key={step.stepId}>
          <ProgressFlower
            ref={(el) => { refs.current[i] = el; }}
            step={step}
            status={flowerStatuses[i] ?? "pending"}
          />
          {/* 연결선 (마지막 제외) */}
          {i < steps.length - 1 && layout === "horizontal" && (
            <div
              className={[
                "flex-1 h-0.5 mt-5 rounded-full transition-colors duration-500",
                flowerStatuses[i] === "done"
                  ? "bg-status-done"
                  : "bg-muted",
              ].join(" ")}
            />
          )}
        </React.Fragment>
      ))}
    </div>
  );
}
