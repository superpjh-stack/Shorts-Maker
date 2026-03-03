# Feature Design: bee-animation

**작성일**: 2026-02-28
**담당**: Frontend Architect
**상태**: Final Draft
**참조 Plan**: `docs/01-plan/features/bee-animation.plan.md`

---

## 목차

1. [컴포넌트 아키텍처](#1-컴포넌트-아키텍처)
2. [컴포넌트 상세 설계](#2-컴포넌트-상세-설계)
3. [애니메이션 명세](#3-애니메이션-명세)
4. [SSE 이벤트 연동 설계](#4-sse-이벤트-연동-설계)
5. [상태 관리 설계](#5-상태-관리-설계)
6. [반응형 디자인](#6-반응형-디자인)
7. [접근성 (a11y)](#7-접근성-a11y)
8. [ASCII UI 목업](#8-ascii-ui-목업)
9. [구현 파일 목록](#9-구현-파일-목록)
10. [기술적 의존성](#10-기술적-의존성)

---

## 1. 컴포넌트 아키텍처

### 1.1 컴포넌트 트리

```
BeeAnimationOverlay                   ← 최상위 오버레이 컨테이너
├── PipelineStageIndicator            ← 7개 단계 꽃 레이아웃 컨테이너
│   └── ProgressFlower × 7           ← 각 단계별 꽃 컴포넌트
├── BeeCharacter                      ← 벌 SVG + 이동/호버/에러 애니메이션
│   └── ErrorBubble (조건부)          ← 에러 시 말풍선
└── ErrorAnimation (조건부)           ← 쓰러짐 오버레이
```

### 1.2 컴포넌트 역할 요약

| 컴포넌트 | 역할 |
|---------|------|
| `BeeAnimationOverlay` | 전체 오버레이 조율, SSE 상태 수신, 자식 배치 |
| `BeeCharacter` | 벌 SVG 렌더, 이동/호버/에러 애니메이션 제어 |
| `ProgressFlower` | 단계별 꽃 아이콘, 활성/완료/에러 상태 시각화 |
| `PipelineStageIndicator` | 반응형 꽃 배치 (수평/수직/그리드) |
| `ErrorAnimation` | 에러 쓰러짐 전체 화면 효과 |

---

## 2. 컴포넌트 상세 설계

### 2.1 `BeeAnimationOverlay`

**위치**: `components/bee-animation/bee-animation-overlay.tsx`

**책임**:
- `useBeeAnimationStore`에서 벌 상태 구독
- `useJobStream` 훅 이벤트를 벌 상태로 변환
- 오버레이 진입/퇴장 애니메이션 관리 (`AnimatePresence`)
- 자식 컴포넌트에게 꽃 위치 좌표 전달 (`ref` 기반)

**Props 인터페이스**:

```typescript
interface BeeAnimationOverlayProps {
  jobId: string;
  onComplete?: () => void;   // upload_done 이벤트 후 콜백
  onError?: (message: string) => void;
  className?: string;
}
```

**구현 포인트**:
- `position: relative` 컨테이너로, 내부 `BeeCharacter`는 `position: absolute`로 배치
- `useRef<HTMLDivElement[]>`로 각 꽃의 DOM 위치를 측정해 벌 목적지 좌표 계산
- `ResizeObserver`로 화면 크기 변경 시 좌표 재계산

---

### 2.2 `BeeCharacter`

**위치**: `components/bee-animation/bee-character.tsx`

**책임**:
- 벌 SVG 캐릭터 렌더링
- Framer Motion으로 위치 이동 (`animate={{ x, y }}`)
- 비행 중 날개짓 CSS keyframe 루프
- 꽃 도착 시 호버 애니메이션 (위아래 흔들기)
- 에러 시 쓰러짐 회전 애니메이션

**Props 인터페이스**:

```typescript
type BeeState = "idle" | "flying" | "hovering" | "dancing" | "falling";

interface BeeCharacterProps {
  state: BeeState;
  targetPosition: { x: number; y: number };  // 픽셀 좌표 (꽃 중심점)
  currentStep: number;                         // 0-6 (꽃 인덱스)
  onArrival?: () => void;                      // 목적지 도착 콜백
}
```

**구현 포인트**:
- 벌 SVG는 인라인으로 포함 (외부 에셋 의존 없음, 로딩 지연 방지)
- 날개 SVG 요소에 `animate-bee-wings` CSS keyframe 적용
- `motion.div` 의 `transition` 에 `type: "spring"` 사용하여 자연스러운 궤적
- `aria-label`은 현재 `BeeState`에 따라 동적으로 변경

---

### 2.3 `ProgressFlower`

**위치**: `components/bee-animation/progress-flower.tsx`

**책임**:
- 단계별 꽃 아이콘과 라벨 렌더링
- 상태(pending/active/done/error)에 따른 시각 변화
- 벌 도착 시 꽃 "피어나는" 스케일 애니메이션

**Props 인터페이스**:

```typescript
type FlowerStatus = "pending" | "active" | "done" | "error";

interface ProgressFlowerProps {
  step: {
    index: number;        // 0-6
    label: string;        // "검색", "다운로드", ...
    icon: React.ReactNode;
    sseEvent: string;     // 연결된 SSE 이벤트 타입
  };
  status: FlowerStatus;
  ref?: React.Ref<HTMLDivElement>;  // 좌표 측정용
}
```

**상태별 시각 명세**:

| 상태 | 색상 | 아이콘 변화 | 애니메이션 |
|------|------|------------|-----------|
| `pending` | `text-muted-foreground` / Zinc-300 | 꽃 아이콘 (흐림) | 없음 |
| `active` | `text-brand-from` / Indigo-500 | 꽃 아이콘 (선명) + pulse ring | pulse glow |
| `done` | `text-status-done` / Green-500 | 꽃 + 체크마크 overlay | scale-in spring |
| `error` | `text-status-error` / Red-500 | 꽃 + × 아이콘 | shake 3회 |

**구현 포인트**:
- 색상만으로 상태를 구분하지 않도록 아이콘+라벨 조합 (NFR-06 준수)
- `done` 체크마크는 SVG stroke-dashoffset 애니메이션으로 "그려지는" 효과
- `ref`는 `forwardRef`로 부모(`PipelineStageIndicator`)에 노출

---

### 2.4 `PipelineStageIndicator`

**위치**: `components/bee-animation/pipeline-stage-indicator.tsx`

**책임**:
- 7개 `ProgressFlower`를 반응형으로 배치
- 꽃 사이 연결선 렌더링 (SVG path 또는 CSS border)
- 각 꽃의 DOM ref를 수집해 부모에게 좌표 배열 전달

**Props 인터페이스**:

```typescript
interface PipelineStageIndicatorProps {
  steps: FlowerStep[];
  flowerStatuses: FlowerStatus[];
  onRefsReady: (refs: React.RefObject<HTMLDivElement>[]) => void;
  layout: "horizontal" | "vertical" | "grid";
}

interface FlowerStep {
  index: number;
  label: string;
  icon: React.ReactNode;
  sseEvent: string;
}
```

**구현 포인트**:
- `layout` prop은 `BeeAnimationOverlay`에서 `useMediaQuery`로 결정
- 연결선은 완료 꽃 사이에서는 색상이 채워지는 그라디언트 진행 효과
- `useImperativeHandle`로 외부에서 좌표 재측정 트리거 가능

---

### 2.5 `ErrorAnimation`

**위치**: `components/bee-animation/error-animation.tsx`

**책임**:
- 에러 이벤트 수신 시 반투명 오버레이 표시
- 벌 쓰러짐 애니메이션 (회전 + 하강)
- 에러 메시지 말풍선 (`ErrorBubble`)
- 재시도 버튼 표시

**Props 인터페이스**:

```typescript
interface ErrorAnimationProps {
  errorMessage: string;
  failedStep: string;
  onRetry: () => void;
  onDismiss: () => void;
}
```

**구현 포인트**:
- `motion.div`로 `rotate: 90deg` + `y: +40px` 동시 애니메이션
- `ErrorBubble`은 벌 위치 기준 상단에 절대 위치로 배치
- 재시도 버튼은 `bg-gradient-brand` 스타일 적용

---

## 3. 애니메이션 명세

### 3.1 벌 비행 경로 알고리즘

**방식: 웨이포인트 + Spring Physics**

꽃 간 직선 이동이 아닌 아치형 궤적을 위해 중간 제어점을 삽입한다.

```typescript
// 비행 궤적: 현재 위치 → 중간점(위) → 목적지
function calculateFlightPath(from: Point, to: Point): MotionValue[] {
  const midX = (from.x + to.x) / 2;
  const midY = Math.min(from.y, to.y) - 60; // 60px 위로 호(arc)
  return [
    { x: from.x,  y: from.y  },  // 시작
    { x: midX,    y: midY    },  // 정점 (위)
    { x: to.x,    y: to.y    },  // 도착
  ];
}
```

**Framer Motion 적용**:
```typescript
// BeeCharacter 내부
<motion.div
  animate={{ x: targetPosition.x, y: targetPosition.y }}
  transition={{
    type: "spring",
    stiffness: 60,
    damping: 12,
    mass: 0.8,
  }}
/>
```

---

### 3.2 Framer Motion Variants 정의

```typescript
// bee-character.tsx
const beeVariants: Variants = {
  idle: {
    y: [0, -4, 0],
    transition: { repeat: Infinity, duration: 2, ease: "easeInOut" },
  },
  flying: {
    // 위치는 animate prop으로 별도 제어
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
    transition: { duration: 1.5, ease: "easeInOut" },
  },
  falling: {
    rotate: 90,
    y: 40,
    opacity: 0.6,
    transition: { duration: 0.8, ease: "easeIn" },
  },
};

// progress-flower.tsx
const flowerVariants: Variants = {
  pending:  { scale: 1,    opacity: 0.4 },
  active:   { scale: 1.1, opacity: 1,
              transition: { type: "spring", stiffness: 300 } },
  done:     { scale: 1,   opacity: 1 },
  error:    {
    x: [0, -6, 6, -6, 6, 0],
    transition: { duration: 0.5 },
  },
};
```

---

### 3.3 CSS Keyframes (Tailwind 확장)

`tailwind.config.ts`의 `keyframes`에 추가:

```typescript
keyframes: {
  // 벌 날개짓
  "bee-wings": {
    "0%, 100%": { transform: "scaleY(1)" },
    "50%":      { transform: "scaleY(0.3)" },
  },
  // 꽃 pulse ring (active 상태)
  "flower-pulse": {
    "0%":   { boxShadow: "0 0 0 0 hsl(var(--brand-from) / 0.4)" },
    "70%":  { boxShadow: "0 0 0 10px hsl(var(--brand-from) / 0)" },
    "100%": { boxShadow: "0 0 0 0 hsl(var(--brand-from) / 0)" },
  },
  // 체크마크 그리기 (done 상태)
  "check-draw": {
    "0%":   { strokeDashoffset: "100" },
    "100%": { strokeDashoffset: "0" },
  },
  // 에러 shake
  "error-shake": {
    "0%, 100%": { transform: "translateX(0)" },
    "20%":      { transform: "translateX(-6px)" },
    "40%":      { transform: "translateX(6px)" },
    "60%":      { transform: "translateX(-6px)" },
    "80%":      { transform: "translateX(6px)" },
  },
},
animation: {
  "bee-wings":    "bee-wings 0.15s ease-in-out infinite",
  "flower-pulse": "flower-pulse 2s ease-in-out infinite",
  "check-draw":   "check-draw 0.4s ease-out forwards",
  "error-shake":  "error-shake 0.5s ease-out",
},
```

---

### 3.4 단계별 벌 동작 시퀀스

| 단계 | 트리거 | 벌 동작 | 꽃 동작 |
|------|--------|---------|---------|
| 인트로 | 컴포넌트 마운트 | idle → 중앙 등장 (scale 0→1, fade in) | 모든 꽃 pending |
| 꽃 이동 | SSE 이벤트 수신 | flying (spring 이동, rotate 흔들림) | 이전 꽃 done 표시 |
| 꽃 도착 | `onArrival` 콜백 | hovering (위아래 반복) | 현재 꽃 active → pulse ring |
| 꽃 완료 | 다음 이벤트 수신 전 | flying (다음 꽃으로) | 현재 꽃 done → check-draw |
| 업로드 완료 | `upload_done` | dancing (회전 + 스케일) | 마지막 꽃 done + 전체 glow |
| 에러 발생 | `error` SSE | falling (회전 90° + 하강) | 현재 꽃 error + shake |

---

### 3.5 인트로 진입 애니메이션

```typescript
// BeeAnimationOverlay 마운트 시 AnimatePresence 진입
const overlayVariants: Variants = {
  hidden: { opacity: 0, scale: 0.95, y: 20 },
  visible: {
    opacity: 1, scale: 1, y: 0,
    transition: { duration: 0.4, ease: "easeOut" },
  },
  exit: {
    opacity: 0, scale: 0.95, y: -20,
    transition: { duration: 0.3 },
  },
};
```

---

## 4. SSE 이벤트 연동 설계

### 4.1 use-job-stream 훅과의 인터페이스

기존 `use-job-stream` 훅은 `job-store`를 직접 업데이트한다. `BeeAnimationOverlay`는 스토어를 구독해 단계 변화를 감지한다.

```typescript
// BeeAnimationOverlay 내부
const { currentStep, beeState, flowerStatuses } = useBeeAnimationStore(
  (s) => s.getAnimationState(jobId)
);

// job-store에서 SSE 이벤트 → bee-animation-store 동기화
// (미들웨어 방식 또는 useEffect로 구독)
useEffect(() => {
  const unsubscribe = useJobStore.subscribe(
    (state) => state.jobs[jobId],
    (job) => syncBeeState(job, jobId)
  );
  return unsubscribe;
}, [jobId]);
```

---

### 4.2 SSE 이벤트 타입별 벌 상태 매핑

```typescript
// store/bee-animation-store.ts
function syncBeeState(job: JobData, jobId: string): void {
  const lastEvent = job.lastEvent;

  switch (lastEvent?.type) {
    case "step_update":
      if (lastEvent.step.id === "search")     moveBeeTo(jobId, 0);
      if (lastEvent.step.id === "download")   moveBeeTo(jobId, 1);
      if (lastEvent.step.id === "subtitles")  moveBeeTo(jobId, 2);
      if (lastEvent.step.id === "summarize")  moveBeeTo(jobId, 3);
      if (lastEvent.step.id === "edit")       moveBeeTo(jobId, 4);
      if (lastEvent.step.id === "thumbnail")  moveBeeTo(jobId, 5);
      break;

    case "shorts_collected":
      // 검색 꽃 완료 표시
      setFlowerDone(jobId, 0);
      break;

    case "summary_done":
      setFlowerDone(jobId, 3);
      moveBeeTo(jobId, 4);
      break;

    case "edit_done":
      setFlowerDone(jobId, 4);
      break;

    case "upload_done":
      setFlowerDone(jobId, 6);
      setBeeState(jobId, "dancing");
      break;

    case "error":
      setBeeState(jobId, "falling");
      setFlowerError(jobId, currentStep);
      break;
  }
}
```

### 4.3 이벤트 → 꽃 인덱스 매핑 테이블

| SSE 이벤트 | step.id / type | 이동 꽃 인덱스 | 완료 꽃 인덱스 | 벌 상태 |
|-----------|---------------|--------------|--------------|--------|
| `step_update` | `search` | 0 | — | flying |
| `shorts_collected` | — | — | 0 | hovering |
| `step_update` | `download` | 1 | — | flying |
| `step_update` | `subtitles` | 2 | — | flying |
| `step_update` | `summarize` | 3 | — | flying |
| `summary_done` | — | 4 | 3 | flying |
| `step_update` | `edit` | 4 | — | flying |
| `edit_done` | — | — | 4 | hovering |
| `step_update` | `thumbnail` | 5 | — | flying |
| `step_update` | `upload` | 6 | — | flying |
| `upload_done` | — | — | 6 | dancing |
| `error` | — | — | currentStep | falling |

---

## 5. 상태 관리 설계

### 5.1 새 Zustand Store: `bee-animation-store.ts`

job-store를 오염시키지 않도록 분리된 스토어를 사용한다.

**위치**: `store/bee-animation-store.ts`

```typescript
interface BeeAnimationState {
  // 잡별 상태 (여러 탭/작업 지원)
  animations: Record<string, JobAnimationData>;

  // Actions
  moveBeeTo: (jobId: string, flowerIndex: number) => void;
  setBeeState: (jobId: string, state: BeeState) => void;
  setFlowerDone: (jobId: string, index: number) => void;
  setFlowerError: (jobId: string, index: number) => void;
  setFlowerActive: (jobId: string, index: number) => void;
  resetAnimation: (jobId: string) => void;
  getAnimationState: (jobId: string) => JobAnimationData;
}

interface JobAnimationData {
  currentStep: number;            // 현재 벌 위치 (꽃 인덱스 0-6)
  beeState: BeeState;             // 벌 현재 상태
  flowerStatuses: FlowerStatus[]; // 7개 꽃 상태 배열
  errorMessage?: string;          // 에러 메시지
  targetPosition: { x: number; y: number }; // 픽셀 좌표 (DOM 측정 후 설정)
}

const defaultAnimationData = (): JobAnimationData => ({
  currentStep: -1,               // -1: 아직 시작 전
  beeState: "idle",
  flowerStatuses: Array(7).fill("pending"),
  targetPosition: { x: 0, y: 0 },
});
```

### 5.2 job-store와의 동기화 전략

`BeeAnimationOverlay` 내부에서 `useEffect`로 `job-store`를 구독하고, 이벤트 변화 시 `bee-animation-store`의 액션을 호출한다.

```typescript
// BeeAnimationOverlay 내부 (hooks/use-bee-sync.ts로 추출 권장)
export function useBeeSyncWithJobStore(jobId: string) {
  const moveBeeTo = useBeeAnimationStore((s) => s.moveBeeTo);
  const setBeeState = useBeeAnimationStore((s) => s.setBeeState);
  // ... 기타 액션

  useEffect(() => {
    return useJobStore.subscribe(
      (state) => state.jobs[jobId]?.lastEvent,
      (lastEvent) => {
        if (!lastEvent) return;
        syncBeeState(lastEvent, jobId, { moveBeeTo, setBeeState, ... });
      }
    );
  }, [jobId]);
}
```

**job-store 확장 필요 사항**:
- `JobData.lastEvent: SSEEvent | null` 필드 추가
- `updateJob` 함수에서 이벤트를 `lastEvent`에 저장

---

## 6. 반응형 디자인

### 6.1 브레이크포인트별 레이아웃

| 브레이크포인트 | 꽃 배치 | 벌 이동 경로 | 컴포넌트 크기 |
|--------------|--------|------------|-------------|
| `< 768px` (모바일) | 수직 1열 (7행) | 상 → 하 | 꽃 32px, 벌 28px |
| `768px ~ 1023px` (태블릿) | 2열 그리드 (4+3) | 지그재그 | 꽃 40px, 벌 36px |
| `>= 1024px` (데스크톱) | 수평 1열 (7열) | 좌 → 우 | 꽃 48px, 벌 44px |

### 6.2 모바일 간소화 전략

`prefers-reduced-motion` 또는 모바일 성능 고려 시:
- 벌 이동 경로: spring 대신 CSS transition (GPU 부하 절감)
- 날개짓 keyframe: 비활성화 (`will-change` 제거)
- 꽃 pulse ring: 단순 opacity 토글로 대체

```typescript
// 반응형 레이아웃 결정 훅
function useBeeLayout(): "horizontal" | "vertical" | "grid" {
  const { width } = useWindowSize();
  if (width < 768)  return "vertical";
  if (width < 1024) return "grid";
  return "horizontal";
}
```

### 6.3 모바일용 간소화 컴포넌트 구조

모바일에서는 `BeeAnimationOverlay` 대신 전체 크기를 줄인 인라인 패널로 표시:

```
┌─────────────────────────────┐
│  🐝  검색 → 다운 → AI → 편집 → 업로드  │
│       [진행 단계 텍스트]           │
└─────────────────────────────┘
```

---

## 7. 접근성 (a11y)

### 7.1 prefers-reduced-motion 지원

```typescript
// hooks/use-reduced-motion.ts
export function usePrefersReducedMotion(): boolean {
  const [prefersReduced, setPrefersReduced] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setPrefersReduced(mq.matches);
    const handler = (e: MediaQueryListEvent) => setPrefersReduced(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);
  return prefersReduced;
}
```

**모션 감소 모드 처리**:
- 벌 이동: `transition: { duration: 0 }` (즉시 이동)
- 날개짓/pulse: 비활성화
- 상태 변화: 색상+아이콘 변화만 유지 (시각적 피드백 보존)

### 7.2 ARIA 레이블

```typescript
// BeeCharacter 내부
<motion.div
  role="img"
  aria-label={`파이프라인 처리 중: ${STEP_LABELS[currentStep]} 단계 ${ariaStateLabel[beeState]}`}
  aria-live="polite"
  aria-atomic="true"
>
  {/* 벌 SVG */}
</motion.div>

// ProgressFlower 내부
<div
  role="listitem"
  aria-label={`${step.label}: ${STATUS_ARIA_LABELS[status]}`}
>
  {/* 꽃 아이콘 */}
</div>

// PipelineStageIndicator 컨테이너
<div role="list" aria-label="파이프라인 진행 단계">
  {/* ProgressFlower × 7 */}
</div>
```

**상태별 aria-label 문자열**:
```typescript
const STATUS_ARIA_LABELS: Record<FlowerStatus, string> = {
  pending:  "대기 중",
  active:   "처리 중",
  done:     "완료",
  error:    "오류 발생",
};

const ariaStateLabel: Record<BeeState, string> = {
  idle:     "대기",
  flying:   "이동 중",
  hovering: "처리 중",
  dancing:  "모든 작업 완료",
  falling:  "오류로 중단",
};
```

---

## 8. ASCII UI 목업

### 8.1 데스크톱 — 진행 중 (꽃 #3 AI 단계)

```
┌──────────────────────────────────────────────────────────────────┐
│                      파이프라인 진행 상태                          │
│                                                                  │
│   🌸✓    🌸✓    🌸✓    🌸🐝    🌸○    🌸○    🌸○              │
│  검색    다운   자막    AI    편집   썸네일  업로드               │
│  (완료)  (완료) (완료) (진행)  (대기)  (대기)  (대기)            │
│   ●━━━━━━●━━━━━━●━━━━━━●━━━━━━○━━━━━━○━━━━━━○                  │
│                         ↑                                        │
│                     🐝 (hovering)                                │
│                    [AI 요약 중...]                                │
│                                                                  │
│  ──────────────────────────────────────────────────────────────  │
│  로그                                                  [접기 ∧]  │
│  > 검색 완료: 10개 영상 발견                                       │
│  > 다운로드 완료: 10/10                                           │
│  > 자막 추출 완료: 9/10                                           │
│  > AI 요약 중... (3/10)                                           │
└──────────────────────────────────────────────────────────────────┘
```

### 8.2 데스크톱 — 완료 (성공 댄스)

```
┌──────────────────────────────────────────────────────────────────┐
│                      파이프라인 완료! 🎉                           │
│                                                                  │
│   🌸✓    🌸✓    🌸✓    🌸✓    🌸✓    🌸✓    🌸✓              │
│  검색    다운   자막    AI    편집   썸네일  업로드               │
│  (완료)  (완료) (완료) (완료) (완료) (완료) (완료)               │
│   ●━━━━━━●━━━━━━●━━━━━━●━━━━━━●━━━━━━●━━━━━━●   ← 전체 green  │
│                                              🐝                  │
│                                          (dancing 🕺)           │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  ✅ 모든 단계 완료! YouTube 업로드 성공                    │    │
│  │          [편집 영상 확인하기 →]                            │    │
│  └──────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

### 8.3 데스크톱 — 에러 상태

```
┌──────────────────────────────────────────────────────────────────┐
│                      파이프라인 오류                               │
│                                                                  │
│   🌸✓    🌸✓    🌸✓    🌸✗    🌸○    🌸○    🌸○              │
│  검색    다운   자막    AI    편집   썸네일  업로드               │
│  (완료)  (완료) (완료) (오류) (대기) (대기) (대기)               │
│   ●━━━━━━●━━━━━━●━━━━━━✕━━━━━━○━━━━━━○━━━━━━○                  │
│                   ╭─────────────────────╮                        │
│                   │ ⚠ Claude API 오류   │  ← ErrorBubble        │
│                   │ API 한도 초과        │                        │
│                   ╰─────────────────────╯                        │
│                   🐝💫 (falling, 90° rotate)                    │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  ❌ AI 요약 단계에서 오류가 발생했습니다                   │    │
│  │  [다시 시도]              [취소]                           │    │
│  └──────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

### 8.4 모바일 — 진행 중 (수직 배치)

```
┌──────────────────────────────┐
│   파이프라인 진행 상태         │
│                              │
│   🌸✓  검색      (완료)      │
│    |                         │
│   🌸✓  다운로드   (완료)      │
│    |                         │
│   🌸✓  자막       (완료)      │
│    |                         │
│   🌸🐝 AI        (진행중)    │
│    |    (hovering)           │
│   🌸○  편집       (대기)     │
│    |                         │
│   🌸○  썸네일     (대기)     │
│    |                         │
│   🌸○  업로드     (대기)     │
│                              │
│   3 / 7 단계  ████░░░░ 43%  │
└──────────────────────────────┘
```

### 8.5 모바일 — 에러 상태

```
┌──────────────────────────────┐
│   파이프라인 오류              │
│                              │
│   🌸✓  검색      (완료)      │
│   🌸✓  다운로드   (완료)      │
│   🌸✓  자막       (완료)      │
│   🌸✗  AI        (오류)      │
│   ╭──────────────────────╮   │
│   │ ⚠ Claude API 오류    │   │
│   ╰──────────────────────╯   │
│   🐝💫 (falling)            │
│                              │
│  [다시 시도]    [취소]        │
└──────────────────────────────┘
```

---

## 9. 구현 파일 목록

### 9.1 신규 생성 파일

| 파일 경로 | 역할 |
|---------|------|
| `components/bee-animation/bee-animation-overlay.tsx` | 메인 오버레이 컨테이너 |
| `components/bee-animation/bee-character.tsx` | 벌 SVG + 애니메이션 |
| `components/bee-animation/progress-flower.tsx` | 단계별 꽃 컴포넌트 |
| `components/bee-animation/pipeline-stage-indicator.tsx` | 꽃 배치 레이아웃 |
| `components/bee-animation/error-animation.tsx` | 에러 쓰러짐 애니메이션 |
| `components/bee-animation/error-bubble.tsx` | 에러 말풍선 |
| `components/bee-animation/index.ts` | 배럴 익스포트 |
| `store/bee-animation-store.ts` | 벌 애니메이션 Zustand 스토어 |
| `hooks/use-bee-sync.ts` | job-store ↔ bee-animation-store 동기화 훅 |
| `hooks/use-reduced-motion.ts` | prefers-reduced-motion 훅 |
| `hooks/use-bee-layout.ts` | 반응형 레이아웃 결정 훅 |

### 9.2 수정 파일

| 파일 경로 | 변경 내용 |
|---------|---------|
| `store/job-store.ts` | `JobData`에 `lastEvent: SSEEvent \| null` 필드 추가 |
| `app/job/[id]/page.tsx` | `BeeAnimationOverlay` 마운트 추가 |
| `tailwind.config.ts` | `bee-wings`, `flower-pulse`, `check-draw`, `error-shake` keyframe 추가 |

### 9.3 변경하지 않는 파일

| 파일 | 이유 |
|------|------|
| `hooks/use-job-stream.ts` | 이미 SSE 구독 처리, 인터페이스 변경 불필요 |
| `hooks/use-create-job.ts` | 잡 생성 로직 변경 없음 |
| `components/workflow-progress.tsx` | 기존 텍스트 로그와 벌 애니메이션 공존 (FR-12) |
| `lib/api-client.ts` | 백엔드 API 변경 없음 |

---

## 10. 기술적 의존성

### 10.1 필요 패키지

| 패키지 | 버전 | 용도 | 설치 여부 |
|--------|------|------|----------|
| `framer-motion` | ^11.x | 벌 이동/진입/댄스 애니메이션 | 신규 설치 필요 |
| `zustand` | ^5.x | bee-animation-store | 이미 설치됨 |
| `tailwindcss` | ^4.x | CSS keyframes, 스타일링 | 이미 설치됨 |

**설치 명령**:
```bash
npm install framer-motion
```

### 10.2 SVG 에셋 전략

외부 에셋(Lottie JSON 등) 없이 인라인 SVG로 구현한다.

**벌 SVG 구조**:
```tsx
// bee-character.tsx 내부 인라인 SVG
<svg viewBox="0 0 44 44" fill="none" xmlns="http://www.w3.org/2000/svg">
  {/* 몸통 */}
  <ellipse cx="22" cy="24" rx="10" ry="12" fill="#F59E0B" />
  {/* 줄무늬 */}
  <rect x="12" y="22" width="20" height="3" rx="1" fill="#1C1917" />
  <rect x="12" y="27" width="20" height="3" rx="1" fill="#1C1917" />
  {/* 날개 (애니메이션 대상) */}
  <ellipse className="animate-bee-wings" cx="12" cy="16" rx="9" ry="6"
           fill="white" fillOpacity="0.7" />
  <ellipse className="animate-bee-wings" cx="32" cy="16" rx="9" ry="6"
           fill="white" fillOpacity="0.7" />
  {/* 눈 */}
  <circle cx="19" cy="20" r="2" fill="#1C1917" />
  <circle cx="25" cy="20" r="2" fill="#1C1917" />
  {/* 더듬이 */}
  <line x1="18" y1="14" x2="14" y2="8" stroke="#1C1917" strokeWidth="1.5"
        strokeLinecap="round" />
  <line x1="26" y1="14" x2="30" y2="8" stroke="#1C1917" strokeWidth="1.5"
        strokeLinecap="round" />
</svg>
```

**꽃 아이콘**: shadcn/ui와 함께 제공되는 `lucide-react` 아이콘 활용

| 단계 | 아이콘 | lucide 아이콘명 |
|------|--------|----------------|
| 검색 | 돋보기 | `Search` |
| 다운로드 | 다운 화살표 | `Download` |
| 자막 | 텍스트 버블 | `MessageSquare` |
| AI 요약 | 스파클 | `Sparkles` |
| 편집 | 가위 | `Scissors` |
| 썸네일 | 이미지 | `Image` |
| 업로드 | 업로드 | `Upload` |

### 10.3 브라우저 호환성

| 기능 | Chrome | Safari | Firefox | Edge |
|------|--------|--------|---------|------|
| Framer Motion | ✅ | ✅ | ✅ | ✅ |
| CSS Keyframes | ✅ | ✅ | ✅ | ✅ |
| ResizeObserver | ✅ | ✅ | ✅ | ✅ |
| prefers-reduced-motion | ✅ | ✅ | ✅ | ✅ |

---

## 부록 — 7개 파이프라인 단계 정의

```typescript
// 구현 시 상수로 정의
export const PIPELINE_STEPS: FlowerStep[] = [
  { index: 0, label: "검색",    icon: <Search />,       sseEvent: "step_update:search" },
  { index: 1, label: "다운로드", icon: <Download />,     sseEvent: "step_update:download" },
  { index: 2, label: "자막",    icon: <MessageSquare />, sseEvent: "step_update:subtitles" },
  { index: 3, label: "AI 요약", icon: <Sparkles />,     sseEvent: "summary_done" },
  { index: 4, label: "편집",    icon: <Scissors />,     sseEvent: "edit_done" },
  { index: 5, label: "썸네일",  icon: <Image />,        sseEvent: "step_update:thumbnail" },
  { index: 6, label: "업로드",  icon: <Upload />,       sseEvent: "upload_done" },
];
```

---

*Generated by PDCA Team Mode | Frontend Architect | 2026-02-28*
