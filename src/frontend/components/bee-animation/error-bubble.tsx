"use client";

import { motion } from "framer-motion";
import { AlertTriangle } from "lucide-react";

interface ErrorBubbleProps {
  message: string;
}

export function ErrorBubble({ message }: ErrorBubbleProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8, scale: 0.9 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9 }}
      transition={{ duration: 0.2 }}
      className="absolute bottom-full left-1/2 -translate-x-1/2 mb-3 z-20 pointer-events-none"
    >
      <div className="relative flex items-start gap-2 bg-destructive text-destructive-foreground text-xs rounded-lg px-3 py-2 max-w-[200px] shadow-lg">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        <span className="break-words">{message}</span>
        {/* 말풍선 꼬리 */}
        <span className="absolute left-1/2 -translate-x-1/2 top-full w-0 h-0 border-l-4 border-r-4 border-t-4 border-l-transparent border-r-transparent border-t-destructive" />
      </div>
    </motion.div>
  );
}
