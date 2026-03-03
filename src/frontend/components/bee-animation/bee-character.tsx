"use client";

import { motion, type Variants } from "framer-motion";
import type { BeeState } from "@/store/bee-animation-store";
import { usePrefersReducedMotion } from "@/hooks/use-reduced-motion";

interface BeeCharacterProps {
  state: BeeState;
  position: { x: number; y: number };
  currentStep: number;
  onArrival?: () => void;
}

const STEP_LABELS = ["검색", "다운로드", "AI 요약", "편집", "업로드"];

const STATE_ARIA: Record<BeeState, string> = {
  idle:     "대기",
  flying:   "이동 중",
  hovering: "처리 중",
  dancing:  "모든 작업 완료",
  falling:  "오류로 중단",
};

const beeVariants: Variants = {
  idle: {
    y: [0, -4, 0],
    transition: { repeat: Infinity, duration: 2, ease: "easeInOut" },
  },
  flying: {
    rotate: [0, 5, -5, 0],
    transition: { repeat: Infinity, duration: 0.4 },
  },
  hovering: {
    y: [0, -8, 0],
    scale: [1, 1.05, 1],
    transition: { repeat: Infinity, duration: 1.2, ease: "easeInOut" },
  },
  dancing: {
    rotate: [0, 15, -15, 15, -15, 0],
    scale: [1, 1.2, 1, 1.2, 1],
    transition: { duration: 1.5, ease: "easeInOut", repeat: 2 },
  },
  falling: {
    rotate: 90,
    y: 40,
    opacity: 0.6,
    transition: { duration: 0.8, ease: "easeIn" },
  },
};

export function BeeCharacter({ state, position, currentStep, onArrival }: BeeCharacterProps) {
  const reduced = usePrefersReducedMotion();

  const stepLabel = STEP_LABELS[currentStep] ?? "";
  const ariaLabel = `파이프라인 처리 중: ${stepLabel} 단계 ${STATE_ARIA[state]}`;

  return (
    <motion.div
      className="absolute z-10 pointer-events-none"
      style={{ left: 0, top: 0 }}
      animate={
        reduced
          ? { x: position.x - 22, y: position.y - 22 }
          : { x: position.x - 22, y: position.y - 22 }
      }
      transition={
        reduced
          ? { duration: 0 }
          : { type: "spring", stiffness: 60, damping: 12, mass: 0.8 }
      }
      onAnimationComplete={() => {
        if (state === "flying") onArrival?.();
      }}
    >
      <motion.div
        variants={reduced ? {} : beeVariants}
        animate={state}
        role="img"
        aria-label={ariaLabel}
        aria-live="polite"
        aria-atomic="true"
      >
        {/* 인라인 벌 SVG */}
        <svg
          width="44"
          height="44"
          viewBox="0 0 44 44"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          {/* 몸통 */}
          <ellipse cx="22" cy="26" rx="10" ry="12" fill="#F59E0B" />
          {/* 줄무늬 */}
          <rect x="12" y="23" width="20" height="3.5" rx="1.5" fill="#1C1917" />
          <rect x="12" y="29" width="20" height="3.5" rx="1.5" fill="#1C1917" />
          {/* 날개 좌 */}
          <ellipse
            className={reduced ? "" : "animate-bee-wings"}
            cx="11"
            cy="17"
            rx="10"
            ry="6"
            fill="white"
            fillOpacity="0.75"
          />
          {/* 날개 우 */}
          <ellipse
            className={reduced ? "" : "animate-bee-wings"}
            cx="33"
            cy="17"
            rx="10"
            ry="6"
            fill="white"
            fillOpacity="0.75"
          />
          {/* 눈 */}
          <circle cx="19" cy="21" r="2" fill="#1C1917" />
          <circle cx="25" cy="21" r="2" fill="#1C1917" />
          {/* 더듬이 */}
          <line x1="18" y1="15" x2="13" y2="8"  stroke="#1C1917" strokeWidth="1.5" strokeLinecap="round" />
          <line x1="26" y1="15" x2="31" y2="8"  stroke="#1C1917" strokeWidth="1.5" strokeLinecap="round" />
          <circle cx="12" cy="7" r="2" fill="#F59E0B" />
          <circle cx="32" cy="7" r="2" fill="#F59E0B" />
        </svg>
      </motion.div>
    </motion.div>
  );
}
