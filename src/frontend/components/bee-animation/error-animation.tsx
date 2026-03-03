"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Button } from "@/components/ui/button";
import { RefreshCw, X } from "lucide-react";

interface ErrorAnimationProps {
  errorMessage: string;
  failedStep: string;
  onRetry: () => void;
  onDismiss: () => void;
}

export function ErrorAnimation({ errorMessage, failedStep, onRetry, onDismiss }: ErrorAnimationProps) {
  return (
    <AnimatePresence>
      <motion.div
        key="error-overlay"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="mt-4 rounded-xl border border-destructive/30 bg-destructive/5 p-4"
      >
        <div className="flex items-start gap-3">
          <div className="shrink-0 text-destructive text-lg">🐝💫</div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-destructive">
              {failedStep} 단계에서 오류가 발생했습니다
            </p>
            <p className="text-xs text-muted-foreground mt-1 break-words">{errorMessage}</p>
            <div className="flex gap-2 mt-3">
              <Button size="sm" variant="destructive" onClick={onRetry}>
                <RefreshCw className="h-3.5 w-3.5 mr-1.5" />
                다시 시도
              </Button>
              <Button size="sm" variant="ghost" onClick={onDismiss}>
                <X className="h-3.5 w-3.5 mr-1.5" />
                닫기
              </Button>
            </div>
          </div>
        </div>
      </motion.div>
    </AnimatePresence>
  );
}
