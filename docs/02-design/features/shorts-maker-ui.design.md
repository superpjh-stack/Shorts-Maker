# [Design] shorts-maker UI/UX

## 개요

YouTube Shorts 자동화 시스템의 Next.js 기반 대시보드 UI/UX 설계 문서.
사용자가 키워드를 입력하면 검색 → 다운로드 → AI 요약 → 편집 → 업로드 전체 파이프라인을 모니터링하고 제어할 수 있는 인터페이스.

---

## 1. 페이지 구조 (Next.js App Router)

```
app/
├── page.tsx                    # / - 메인 (키워드 입력 + 최근 작업 목록)
├── job/
│   └── [id]/
│       ├── page.tsx            # /job/[id] - 워크플로우 실시간 진행 상태
│       └── preview/
│           └── page.tsx        # /job/[id]/preview - 영상 미리보기 + 업로드 승인
└── history/
    └── page.tsx                # /history - 업로드 이력 관리
```

### 1.1 `/` - 메인 페이지

**목적**: 키워드 입력으로 새 작업 시작 + 최근 작업 현황 요약

**레이아웃**:
- 상단: KeywordInput 컴포넌트 (핵심 CTA)
- 하단: 최근 작업 목록 (JobList) - 최대 10개

### 1.2 `/job/[id]` - 워크플로우 상태 페이지

**목적**: 진행 중인 작업의 단계별 실시간 진행 상태 표시

**레이아웃**:
- 상단: WorkflowProgress (5단계 스텝퍼)
- 중앙: 현재 단계 상세 정보 (수집된 Shorts 카드 또는 진행 로그)
- 하단: 완료 시 preview 페이지 이동 버튼

### 1.3 `/job/[id]/preview` - 미리보기 & 업로드 승인 페이지

**목적**: 최종 편집 영상 확인 후 업로드 실행

**레이아웃**:
- 좌측: VideoPreview (영상 플레이어)
- 우측: UploadForm (메타데이터 편집 + 업로드 버튼)

### 1.4 `/history` - 이력 관리 페이지

**목적**: 과거 업로드된 영상 목록 + 성과 지표

**레이아웃**:
- 필터 바 (날짜, 상태)
- 업로드 이력 테이블 (제목, 날짜, 조회수, YouTube 링크)

---

## 2. 핵심 컴포넌트 설계

### 2.1 `KeywordInput`

**위치**: `components/keyword-input.tsx`

**기능**:
- 주제/키워드 텍스트 입력
- 옵션 설정 (영상 수, 언어, 최대 길이)
- 작업 시작 트리거

**ASCII 와이어프레임**:

```
┌─────────────────────────────────────────────────────────┐
│                                                         │
│   YouTube Shorts 자동화                                  │
│   ─────────────────────────────────────────────────     │
│                                                         │
│   주제 또는 키워드를 입력하세요                             │
│   ┌───────────────────────────────────────┐             │
│   │  예: "2024 AI 트렌드"                 │             │
│   └───────────────────────────────────────┘             │
│                                                         │
│   ▼ 옵션 (선택)                                          │
│   ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│   │ 영상 수: 10  │  │ 언어: 한국어 │  │ 길이: 60초  │  │
│   └──────────────┘  └──────────────┘  └─────────────┘  │
│                                                         │
│                          ┌─────────────────────────┐   │
│                          │    Shorts 만들기 →      │   │
│                          └─────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

**Props**:
```typescript
interface KeywordInputProps {
  onSubmit: (params: JobParams) => void;
  isLoading?: boolean;
}

interface JobParams {
  keyword: string;
  videoCount: number;       // 기본값: 10
  language: string;         // 기본값: "ko"
  maxDuration: number;      // 초 단위, 기본값: 60
}
```

---

### 2.2 `WorkflowProgress`

**위치**: `components/workflow-progress.tsx`

**기능**:
- 5단계 워크플로우 실시간 진행 상태 표시
- 각 단계: 대기 / 진행 중 / 완료 / 오류 상태
- SSE로 실시간 업데이트 수신

**ASCII 와이어프레임**:

```
┌─────────────────────────────────────────────────────────────────┐
│  작업 진행 상태                                                   │
│                                                                  │
│  ●━━━━━━━●━━━━━━━◌━━━━━━━◌━━━━━━━◌                             │
│  검색     다운로드  AI 요약   편집     업로드                      │
│  완료      진행중    대기      대기      대기                      │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ [다운로드] 영상 3/10 다운로드 중... ████████░░░░  70%    │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ 로그                                                     │   │
│  │ 14:23:01  검색 완료 - 10개 Shorts 발견                   │   │
│  │ 14:23:05  다운로드 시작 (3/10)                           │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

**Props**:
```typescript
type StepStatus = "pending" | "running" | "done" | "error";

interface WorkflowStep {
  id: "search" | "download" | "summarize" | "edit" | "upload";
  label: string;
  status: StepStatus;
  progress?: number;      // 0-100, running 상태일 때만
  message?: string;
}

interface WorkflowProgressProps {
  steps: WorkflowStep[];
  logs: string[];
}
```

---

### 2.3 `ShortsCard`

**위치**: `components/shorts-card.tsx`

**기능**:
- 수집된 Shorts 개별 카드 표시
- 썸네일, 제목, 채널명, 조회수, 좋아요 수
- AI 요약 완료 시 요약 텍스트 표시 (접을 수 있는 아코디언)

**ASCII 와이어프레임**:

```
┌──────────────────────────────────────────┐
│ ┌──────────────┐                         │
│ │              │  제목: AI가 바꾼 세상    │
│ │  [썸네일]    │  채널: TechKorea        │
│ │              │  조회수: 1.2M  좋아요: 45K│
│ └──────────────┘                         │
│                                          │
│ ▼ AI 요약                                │
│ ┌────────────────────────────────────┐   │
│ │ 이 영상은 2024년 AI 기술 발전이    │   │
│ │ 일상에 미친 변화를 다룹니다...     │   │
│ └────────────────────────────────────┘   │
│                              [원본 보기] │
└──────────────────────────────────────────┘
```

**Props**:
```typescript
interface ShortsCardProps {
  video: {
    id: string;
    title: string;
    channelName: string;
    thumbnailUrl: string;
    viewCount: number;
    likeCount: number;
    url: string;
    summary?: string;       // AI 요약 (완료 후 표시)
  };
}
```

---

### 2.4 `VideoPreview`

**위치**: `components/video-preview.tsx`

**기능**:
- 최종 편집 영상 인라인 재생
- 재생/일시정지, 볼륨, 전체화면 컨트롤
- 영상 메타 정보 (총 길이, 해상도)

**ASCII 와이어프레임**:

```
┌────────────────────────────────────────┐
│                                        │
│                                        │
│           [영상 플레이어]               │
│                                        │
│                                        │
├────────────────────────────────────────┤
│  ▶  ──────────────●──────  🔊  ⛶      │
│  00:24 / 00:58                         │
├────────────────────────────────────────┤
│  총 길이: 58초  |  해상도: 1080x1920   │
│  포함 클립: 10개                       │
└────────────────────────────────────────┘
```

**Props**:
```typescript
interface VideoPreviewProps {
  videoUrl: string;
  metadata: {
    duration: number;
    resolution: string;
    clipCount: number;
  };
}
```

---

### 2.5 `UploadForm`

**위치**: `components/upload-form.tsx`

**기능**:
- AI 자동 생성된 제목/설명/태그 표시 및 편집
- 공개 설정 (공개 / 비공개 / 예약)
- 업로드 실행 버튼

**ASCII 와이어프레임**:

```
┌──────────────────────────────────────────┐
│  YouTube 업로드 설정                      │
│  ─────────────────────────────────────   │
│                                          │
│  제목                                    │
│  ┌──────────────────────────────────┐    │
│  │ AI가 바꾼 2024년 10대 순간 🔥    │    │
│  └──────────────────────────────────┘    │
│                                          │
│  설명                                    │
│  ┌──────────────────────────────────┐    │
│  │ 2024년 AI 기술이 우리 일상을...  │    │
│  │ ...                              │    │
│  └──────────────────────────────────┘    │
│                                          │
│  태그                                    │
│  [AI] [2024] [트렌드] [기술] [+추가]     │
│                                          │
│  공개 설정                               │
│  ◉ 공개   ○ 비공개   ○ 예약             │
│                                          │
│  ┌──────────────────────────────────┐    │
│  │        YouTube에 업로드          │    │
│  └──────────────────────────────────┘    │
└──────────────────────────────────────────┘
```

**Props**:
```typescript
interface UploadFormProps {
  initialData: {
    title: string;
    description: string;
    tags: string[];
  };
  onUpload: (data: UploadData) => Promise<void>;
  isUploading?: boolean;
}

interface UploadData {
  title: string;
  description: string;
  tags: string[];
  visibility: "public" | "private" | "scheduled";
  scheduledAt?: Date;
}
```

---

## 3. 실시간 상태 업데이트 전략

### 선택: Server-Sent Events (SSE)

WebSocket 대신 SSE를 선택한 이유:
- 단방향 스트리밍 (서버 → 클라이언트)으로 워크플로우 상태 전달에 충분
- HTTP 기반으로 인프라 설정 단순 (Next.js Route Handler로 구현 가능)
- 자동 재연결 내장
- FastAPI에서 `EventSourceResponse`로 쉽게 구현

### SSE 이벤트 스키마

```typescript
// 서버에서 전송되는 이벤트 타입
type SSEEvent =
  | { type: "step_update"; step: WorkflowStep }
  | { type: "log"; message: string; timestamp: string }
  | { type: "shorts_collected"; videos: ShortsVideo[] }
  | { type: "summary_done"; videoId: string; summary: string }
  | { type: "edit_done"; previewUrl: string }
  | { type: "upload_done"; youtubeUrl: string }
  | { type: "error"; step: string; message: string };
```

### Next.js 구현

```typescript
// app/api/jobs/[id]/stream/route.ts
export async function GET(
  request: Request,
  { params }: { params: { id: string } }
) {
  const stream = new ReadableStream({
    async start(controller) {
      // FastAPI SSE 엔드포인트를 프록시하거나
      // 직접 Redis pub/sub 구독
      const encoder = new TextEncoder();
      const send = (data: SSEEvent) => {
        controller.enqueue(
          encoder.encode(`data: ${JSON.stringify(data)}\n\n`)
        );
      };
      // ... 스트림 로직
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache",
      Connection: "keep-alive",
    },
  });
}
```

### 클라이언트 훅

```typescript
// hooks/use-job-stream.ts
export function useJobStream(jobId: string) {
  const updateJob = useJobStore((s) => s.updateJob);

  useEffect(() => {
    const es = new EventSource(`/api/jobs/${jobId}/stream`);

    es.onmessage = (e) => {
      const event: SSEEvent = JSON.parse(e.data);
      updateJob(jobId, event);
    };

    return () => es.close();
  }, [jobId]);
}
```

---

## 4. 컴포넌트 폴더 구조

```
app/
├── (dashboard)/
│   ├── layout.tsx                # 공통 레이아웃 (사이드바, 헤더)
│   ├── page.tsx                  # 메인 페이지
│   ├── history/
│   │   └── page.tsx
│   └── job/
│       └── [id]/
│           ├── page.tsx
│           └── preview/
│               └── page.tsx
├── api/
│   ├── jobs/
│   │   ├── route.ts              # POST /api/jobs - 작업 생성
│   │   └── [id]/
│   │       ├── route.ts          # GET /api/jobs/[id]
│   │       ├── stream/
│   │       │   └── route.ts      # GET /api/jobs/[id]/stream (SSE)
│   │       └── upload/
│   │           └── route.ts      # POST /api/jobs/[id]/upload
│   └── history/
│       └── route.ts              # GET /api/history
└── layout.tsx                    # 루트 레이아웃

components/
├── keyword-input.tsx
├── workflow-progress.tsx
├── shorts-card.tsx
├── shorts-grid.tsx               # ShortsCard 그리드 컨테이너
├── video-preview.tsx
├── upload-form.tsx
├── job-list.tsx                  # 메인 페이지 최근 작업 목록
├── history-table.tsx
└── ui/                           # shadcn/ui 컴포넌트 (자동 생성)
    ├── button.tsx
    ├── input.tsx
    ├── progress.tsx
    ├── badge.tsx
    ├── card.tsx
    ├── select.tsx
    └── ...

hooks/
├── use-job-stream.ts             # SSE 구독 훅
├── use-create-job.ts             # React Query mutation
└── use-history.ts                # React Query query

lib/
├── api-client.ts                 # FastAPI 클라이언트 함수
└── utils.ts                      # shadcn/ui 유틸 (cn 함수 등)

store/
└── job-store.ts                  # Zustand 스토어
```

---

## 5. 상태 관리 전략

### React Query (서버 상태)

서버에서 가져오는 데이터 관리에 사용:

```typescript
// hooks/use-create-job.ts
export function useCreateJob() {
  const router = useRouter();
  return useMutation({
    mutationFn: (params: JobParams) =>
      apiClient.post<{ jobId: string }>("/jobs", params),
    onSuccess: ({ jobId }) => router.push(`/job/${jobId}`),
  });
}

// hooks/use-history.ts
export function useHistory() {
  return useQuery({
    queryKey: ["history"],
    queryFn: () => apiClient.get<HistoryItem[]>("/history"),
  });
}
```

### Zustand (클라이언트 UI 상태)

SSE로 수신된 실시간 워크플로우 상태 관리:

```typescript
// store/job-store.ts
interface JobState {
  jobs: Record<string, JobData>;
  updateJob: (jobId: string, event: SSEEvent) => void;
}

interface JobData {
  steps: WorkflowStep[];
  logs: string[];
  videos: ShortsVideo[];
  previewUrl?: string;
}

export const useJobStore = create<JobState>((set) => ({
  jobs: {},
  updateJob: (jobId, event) =>
    set((state) => ({
      jobs: {
        ...state.jobs,
        [jobId]: applyEvent(state.jobs[jobId] ?? defaultJobData(), event),
      },
    })),
}));
```

### 역할 분리 원칙

| 상태 유형 | 도구 |
|-----------|------|
| 서버 데이터 (작업 이력, 메타데이터) | React Query |
| 실시간 워크플로우 상태 (SSE 수신) | Zustand |
| 폼 상태 (UploadForm) | React Hook Form |
| URL 상태 (현재 jobId) | Next.js params |

---

## 6. UI 라이브러리 (shadcn/ui 기반)

### 설정

```bash
npx shadcn@latest init
# 선택: New York 스타일, Zinc 베이스 컬러, CSS variables 사용
```

### 사용 컴포넌트 목록

| 컴포넌트 | 용도 |
|----------|------|
| `Button` | 작업 시작, 업로드, 원본 보기 버튼 |
| `Input` | 키워드 입력 필드 |
| `Textarea` | 업로드 설명 편집 |
| `Progress` | 단계별 진행률 표시 |
| `Badge` | 태그, 상태 표시 (완료/진행/오류) |
| `Card` | ShortsCard, JobList 아이템 |
| `Select` | 언어, 영상 수, 공개 설정 선택 |
| `Accordion` | ShortsCard AI 요약 접기/펼치기 |
| `Separator` | 레이아웃 구분선 |
| `Skeleton` | 로딩 상태 플레이스홀더 |
| `Toast` | 업로드 완료/오류 알림 |

### 테마 색상 (Zinc 기반)

```css
/* globals.css */
:root {
  --background: 0 0% 100%;
  --foreground: 240 10% 3.9%;
  --primary: 240 5.9% 10%;       /* 주요 액션 버튼 */
  --destructive: 0 84.2% 60.2%;  /* 오류 상태 */
  --muted: 240 4.8% 95.9%;       /* 배경 카드 */
}
```

### 커스텀 컬러 - 워크플로우 상태

```typescript
const stepStatusColors = {
  pending:  "bg-muted text-muted-foreground",
  running:  "bg-blue-100 text-blue-700 animate-pulse",
  done:     "bg-green-100 text-green-700",
  error:    "bg-red-100 text-red-700",
} satisfies Record<StepStatus, string>;
```

---

## 7. 기술 스택 요약

| 영역 | 기술 | 버전 |
|------|------|------|
| 프레임워크 | Next.js (App Router) | 15.x |
| UI 라이브러리 | shadcn/ui | latest |
| 스타일링 | Tailwind CSS | 4.x |
| 서버 상태 | TanStack Query (React Query) | v5 |
| 클라이언트 상태 | Zustand | v5 |
| 폼 관리 | React Hook Form + Zod | latest |
| 실시간 통신 | SSE (EventSource API) | - |
| 타입 안전성 | TypeScript | 5.x |

---

*Generated by shorts-maker-cto Frontend Architect | 2026-02-27*
