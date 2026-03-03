"use client";

import React, { forwardRef } from "react";
import { motion } from "framer-motion";
import { Check, X } from "lucide-react";
import type { FlowerStatus } from "@/store/bee-animation-store";
import type { FlowerStep } from "./constants";

interface ProgressFlowerProps {
  step: FlowerStep;
  status: FlowerStatus;
}

const STATUS_ARIA: Record<FlowerStatus, string> = {
  pending:  "대기 중",
  active:   "처리 중",
  done:     "완료",
  error:    "오류 발생",
};

const flowerVariants = {
  pending:  { scale: 1,    opacity: 0.4 },
  active:   { scale: 1.15, opacity: 1 },
  done:     { scale: 1,    opacity: 1 },
  error:    { scale: 1,    opacity: 1 },
};

export const ProgressFlower = forwardRef<HTMLDivElement, ProgressFlowerProps>(
  ({ step, status }, ref) => {
    const Icon = step.icon;

    return (
      <div
        ref={ref}
        role="listitem"
        aria-label={`${step.label}: ${STATUS_ARIA[status]}`}
        className="flex flex-col items-center gap-1.5"
      >
        <motion.div
          variants={flowerVariants}
          animate={status}
          transition={{ type: "spring", stiffness: 300, damping: 20 }}
          className={[
            "relative flex items-center justify-center w-12 h-12 rounded-full border-2 transition-colors duration-300",
            status === "pending" && "border-muted bg-muted/30 text-muted-foreground",
            status === "active"  && "border-primary bg-primary/10 text-primary animate-flower-pulse",
            status === "done"    && "border-status-done bg-status-done/10 text-status-done",
            status === "error"   && "border-destructive bg-destructive/10 text-destructive animate-error-shake",
          ]
            .filter(Boolean)
            .join(" ")}
        >
          <Icon className="h-5 w-5" />

          {/* 완료 체크 오버레이 */}
          {status === "done" && (
            <span className="absolute -top-1 -right-1 flex items-center justify-center w-5 h-5 rounded-full bg-status-done text-white">
              <Check className="h-3 w-3" strokeWidth={3} />
            </span>
          )}

          {/* 에러 × 오버레이 */}
          {status === "error" && (
            <span className="absolute -top-1 -right-1 flex items-center justify-center w-5 h-5 rounded-full bg-destructive text-white">
              <X className="h-3 w-3" strokeWidth={3} />
            </span>
          )}
        </motion.div>

        <span
          className={[
            "text-xs font-medium text-center leading-tight",
            status === "pending" && "text-muted-foreground",
            status === "active"  && "text-primary",
            status === "done"    && "text-status-done",
            status === "error"   && "text-destructive",
          ]
            .filter(Boolean)
            .join(" ")}
        >
          {step.label}
        </span>
      </div>
    );
  }
);

ProgressFlower.displayName = "ProgressFlower";
