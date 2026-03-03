"use client";

import { useRef, useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useBeeAnimationStore } from "@/store/bee-animation-store";
import { useBeeSyncWithJobStore } from "@/hooks/use-bee-sync";
import { useBeeLayout } from "@/hooks/use-bee-layout";
import { BeeCharacter } from "./bee-character";
import { PipelineStageIndicator } from "./pipeline-stage-indicator";
import { ErrorAnimation } from "./error-animation";
import { ErrorBubble } from "./error-bubble";
import { PIPELINE_STEPS } from "./constants";

interface BeeAnimationOverlayProps {
  jobId: string;
  onComplete?: () => void;
  onError?: (message: string) => void;
  className?: string;
}

const overlayVariants = {
  hidden:  { opacity: 0, scale: 0.97, y: 12 },
  visible: { opacity: 1, scale: 1,    y: 0 },
  exit:    { opacity: 0, scale: 0.97, y: -12 },
};

export function BeeAnimationOverlay({
  jobId,
  onComplete,
  onError,
  className = "",
}: BeeAnimationOverlayProps) {
  // SSE → bee 상태 동기화
  useBeeSyncWithJobStore(jobId);

  const layout = useBeeLayout();

  const { currentStep, beeState, flowerStatuses, errorMessage, targetPosition } =
    useBeeAnimationStore((s) => s.getAnimationState(jobId));
  const setBeeState = useBeeAnimationStore((s) => s.setBeeState);
  const setTargetPosition = useBeeAnimationStore((s) => s.setTargetPosition);

  const [flowerRects, setFlowerRects] = useState<Array<{ x: number; y: number }>>([]);
  const [errorDismissed, setErrorDismissed] = useState(false);

  // 꽃 위치가 갱신되면 벌 목적지 좌표 업데이트
  useEffect(() => {
    if (currentStep >= 0 && flowerRects[currentStep]) {
      setTargetPosition(jobId, flowerRects[currentStep]);
    }
  }, [currentStep, flowerRects, jobId, setTargetPosition]);

  // 비행 → 도착 시 hovering으로 전환
  const handleBeeArrival = () => {
    if (beeState === "flying") setBeeState(jobId, "hovering");
  };

  // 완료 콜백
  useEffect(() => {
    if (beeState === "dancing") onComplete?.();
  }, [beeState, onComplete]);

  // 에러 콜백
  useEffect(() => {
    if (beeState === "falling" && errorMessage) {
      onError?.(errorMessage);
      setErrorDismissed(false);
    }
  }, [beeState, errorMessage, onError]);

  const STEP_LABELS = ["검색", "다운로드", "AI 요약", "편집", "업로드"];

  return (
    <AnimatePresence>
      <motion.div
        key="bee-overlay"
        initial={{ opacity: 0, scale: 0.97, y: 12 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.97, y: -12 }}
        transition={{ duration: 0.35 }}
        data-bee-container
        className={`relative rounded-xl border bg-card p-6 overflow-hidden ${className}`}
      >
        <p className="text-sm font-medium text-muted-foreground mb-5">
          🐝 파이프라인 진행 중...
        </p>

        {/* 꽃 단계 표시 */}
        <div className="relative">
          <PipelineStageIndicator
            steps={PIPELINE_STEPS}
            flowerStatuses={flowerStatuses}
            layout={layout}
            onRefsReady={setFlowerRects}
          />

          {/* 벌 캐릭터 (절대 위치, 컨테이너 기준) */}
          {flowerRects.length > 0 && (
            <div className="absolute inset-0 pointer-events-none">
              <BeeCharacter
                state={beeState}
                position={
                  currentStep >= 0 && flowerRects[currentStep]
                    ? flowerRects[currentStep]
                    : { x: 0, y: 0 }
                }
                currentStep={currentStep}
                onArrival={handleBeeArrival}
              />
              {/* 에러 말풍선 */}
              {beeState === "falling" && errorMessage && !errorDismissed && (
                <div
                  className="absolute"
                  style={{
                    left: (currentStep >= 0 ? flowerRects[currentStep]?.x ?? 0 : 0),
                    top:  (currentStep >= 0 ? flowerRects[currentStep]?.y ?? 0 : 0),
                  }}
                >
                  <ErrorBubble message={errorMessage} />
                </div>
              )}
            </div>
          )}
        </div>

        {/* 완료 메시지 */}
        {beeState === "dancing" && (
          <motion.p
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-5 text-center text-sm font-medium text-status-done"
          >
            🎉 모든 단계 완료!
          </motion.p>
        )}

        {/* 에러 패널 */}
        {beeState === "falling" && errorMessage && !errorDismissed && (
          <ErrorAnimation
            errorMessage={errorMessage}
            failedStep={STEP_LABELS[currentStep] ?? "알 수 없음"}
            onRetry={() => window.location.reload()}
            onDismiss={() => setErrorDismissed(true)}
          />
        )}
      </motion.div>
    </AnimatePresence>
  );
}
