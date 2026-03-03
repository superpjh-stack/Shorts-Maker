# UX 리디자인 — 디자인 시스템 설계

**작성일**: 2026-02-28
**담당**: Frontend Architect
**상태**: Final Draft
**참조 Plan**: `docs/01-plan/features/ux-redesign.plan.md`

---

## 목차

1. [디자인 토큰](#1-디자인-토큰)
2. [전체 레이아웃 아키텍처](#2-전체-레이아웃-아키텍처)
3. [페이지별 상세 설계](#3-페이지별-상세-설계)
4. [컴포넌트 상세 설계](#4-컴포넌트-상세-설계)
5. [애니메이션 정의](#5-애니메이션-정의)
6. [구현 체크리스트](#6-구현-체크리스트)

---

## 1. 디자인 토큰

### 1.1 CSS 변수 — 다크/라이트 모드 전체

`src/frontend/app/globals.css` 를 아래 내용으로 교체한다.

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

@layer base {
  :root {
    /* ─ 기본 Zinc 팔레트 (라이트) ─ */
    --background:        0 0% 100%;
    --foreground:        240 10% 3.9%;
    --card:              0 0% 100%;
    --card-foreground:   240 10% 3.9%;
    --popover:           0 0% 100%;
    --popover-foreground:240 10% 3.9%;
    --primary:           240 5.9% 10%;
    --primary-foreground:0 0% 98%;
    --secondary:         240 4.8% 95.9%;
    --secondary-foreground:240 5.9% 10%;
    --muted:             240 4.8% 95.9%;
    --muted-foreground:  240 3.8% 46.1%;
    --accent:            240 4.8% 95.9%;
    --accent-foreground: 240 5.9% 10%;
    --destructive:       0 84.2% 60.2%;
    --destructive-foreground:0 0% 98%;
    --border:            240 5.9% 90%;
    --input:             240 5.9% 90%;
    --ring:              240 5.9% 10%;
    --radius:            0.5rem;

    /* ─ 브랜드 포인트 컬러 (Indigo-Violet 그라디언트) ─ */
    --brand-from:        238 84% 67%;   /* indigo-500  #6366f1 */
    --brand-to:          271 91% 65%;   /* violet-500  #8b5cf6 */
    --brand-mid:         255 86% 66%;   /* between     #7c3aed 근사 */

    /* ─ 상태 컬러 시스템 ─ */
    --status-pending:    240 5% 64.9%;
    --status-running:    217 91% 60%;   /* blue-500  */
    --status-done:       142 71% 45%;   /* green-500 */
    --status-error:      0 84.2% 60.2%; /* red-500   */

    /* ─ 글래스모피즘 ─ */
    --glass-bg:          0 0% 100% / 0.7;
    --glass-border:      240 5.9% 90% / 0.8;

    /* ─ 진행률 바 그라디언트 ─ */
    --progress-from:     238 84% 67%;
    --progress-to:       271 91% 65%;
  }

  .dark {
    /* ─ 기본 Zinc 팔레트 (다크) ─ */
    --background:        240 10% 3.9%;
    --foreground:        0 0% 98%;
    --card:              240 10% 5.5%;
    --card-foreground:   0 0% 98%;
    --popover:           240 10% 5.5%;
    --popover-foreground:0 0% 98%;
    --primary:           0 0% 98%;
    --primary-foreground:240 5.9% 10%;
    --secondary:         240 3.7% 15.9%;
    --secondary-foreground:0 0% 98%;
    --muted:             240 3.7% 15.9%;
    --muted-foreground:  240 5% 64.9%;
    --accent:            240 3.7% 15.9%;
    --accent-foreground: 0 0% 98%;
    --destructive:       0 62.8% 30.6%;
    --destructive-foreground:0 0% 98%;
    --border:            240 3.7% 15.9%;
    --input:             240 3.7% 15.9%;
    --ring:              240 4.9% 83.9%;

    /* ─ 브랜드 (다크에서 조금 더 밝게) ─ */
    --brand-from:        238 84% 72%;
    --brand-to:          271 91% 72%;
    --brand-mid:         255 86% 71%;

    /* ─ 상태 컬러 (다크) ─ */
    --status-pending:    240 5% 40%;
    --status-running:    217 91% 65%;
    --status-done:       142 71% 50%;
    --status-error:      0 62.8% 50%;

    /* ─ 글래스모피즘 (다크) ─ */
    --glass-bg:          240 10% 8% / 0.75;
    --glass-border:      240 3.7% 20% / 0.6;
  }
}

@layer base {
  * {
    @apply border-border;
  }
  body {
    @apply bg-background text-foreground antialiased;
    font-feature-settings: "rlig" 1, "calt" 1;
  }
}

/* ─ 유틸리티 클래스 ─────────────────────────────────────────────── */
@layer utilities {
  /* 브랜드 그라디언트 텍스트 */
  .text-gradient-brand {
    background: linear-gradient(
      135deg,
      hsl(var(--brand-from)),
      hsl(var(--brand-to))
    );
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
  }

  /* 브랜드 그라디언트 배경 (버튼, 배지) */
  .bg-gradient-brand {
    background: linear-gradient(
      135deg,
      hsl(var(--brand-from)),
      hsl(var(--brand-to))
    );
  }

  /* 진행률 바 그라디언트 */
  .bg-gradient-progress {
    background: linear-gradient(
      90deg,
      hsl(var(--progress-from)),
      hsl(var(--progress-to))
    );
  }

  /* 글래스모피즘 카드 */
  .glass-card {
    background: hsl(var(--glass-bg));
    backdrop-filter: blur(12px) saturate(1.2);
    -webkit-backdrop-filter: blur(12px) saturate(1.2);
    border: 1px solid hsl(var(--glass-border));
  }

  /* 그라디언트 보더 (활성 입력, 실행 중 스텝) */
  .border-gradient-brand {
    border: 1.5px solid transparent;
    background-clip: padding-box;
    background-image:
      linear-gradient(hsl(var(--background)), hsl(var(--background))),
      linear-gradient(135deg, hsl(var(--brand-from)), hsl(var(--brand-to)));
    background-origin: border-box;
  }

  /* 완료 상태 배지 그라디언트 */
  .badge-done {
    background: linear-gradient(
      135deg,
      hsl(142 71% 45% / 0.15),
      hsl(142 71% 45% / 0.05)
    );
    border: 1px solid hsl(142 71% 45% / 0.3);
    color: hsl(142 71% 35%);
  }
  .dark .badge-done {
    color: hsl(142 71% 60%);
  }
}
```

### 1.2 Tailwind 컬러 확장 (`tailwind.config.ts`)

```ts
// tailwind.config.ts 의 theme.extend.colors 에 추가
colors: {
  brand: {
    from: "hsl(var(--brand-from))",
    to:   "hsl(var(--brand-to))",
  },
  status: {
    pending: "hsl(var(--status-pending))",
    running: "hsl(var(--status-running))",
    done:    "hsl(var(--status-done))",
    error:   "hsl(var(--status-error))",
  },
},
```

### 1.3 그라디언트 정의 요약

| 이름 | 사용처 | 값 |
|------|--------|-----|
| `text-gradient-brand` | Hero 헤드라인, 완료 배지 텍스트 | indigo-500 → violet-500, 135deg |
| `bg-gradient-brand` | CTA 버튼, 활성 배지 배경 | indigo-500 → violet-500, 135deg |
| `bg-gradient-progress` | 전체 진행률 바 fill | indigo-500 → violet-500, 90deg |
| `glass-card` | 진행 중 카드, 로그 패널 | blur(12px) + 반투명 배경 |
| `border-gradient-brand` | 활성 입력 필드, 실행 중 스텝 원 | padding-box 트릭 |

---

## 2. 전체 레이아웃 아키텍처

### 2.1 새 layout.tsx 구조

```
src/frontend/app/layout.tsx
├── <html lang="ko" suppressHydrationWarning>
│   └── <body>
│       └── <ThemeProvider attribute="class" defaultTheme="system" enableSystem>
│           └── <div class="min-h-screen flex flex-col">
│               ├── <SiteHeader />          ← 새 컴포넌트
│               └── <main class="flex-1">
│                   └── {children}
```

**SiteHeader 구조** (새 파일 `components/site-header.tsx`):
```
<header class="border-b sticky top-0 z-40 bg-background/80 backdrop-blur-sm">
  <div class="max-w-5xl mx-auto px-4 h-14 flex items-center justify-between">
    ├── <Logo />          ← 그라디언트 텍스트 로고
    ├── <nav>             ← 홈/이력 링크
    └── <ThemeToggle />   ← 다크/라이트 토글 버튼
```

**ThemeToggle** (`components/theme-toggle.tsx`):
```tsx
// next-themes의 useTheme() 사용
// Sun 아이콘 (라이트 모드) / Moon 아이콘 (다크 모드) 토글
// shadcn Button variant="ghost" size="icon"
```

**의존성 추가 필요**:
```bash
npm install next-themes
```

`providers.tsx` 에 `ThemeProvider` 추가:
```tsx
import { ThemeProvider } from "next-themes";

export function Providers({ children }) {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
        {children}
      </ThemeProvider>
    </QueryClientProvider>
  );
}
```

### 2.2 반응형 브레이크포인트 전략

| 브레이크포인트 | 너비 | 레이아웃 특성 |
|--------------|------|-------------|
| `default` (mobile-first) | 375px+ | 단일 컬럼, 풀 너비 카드, 스택 레이아웃 |
| `sm` | 640px+ | 카드 2열, 옵션 그리드 2열 |
| `md` | 768px+ | 사이드바 표시, 옵션 그리드 3열 |
| `lg` | 1024px+ | preview 2컬럼, hero 여백 확대 |
| `xl` | 1280px+ | max-w-5xl 컨테이너 중앙 정렬 |

**컨테이너 전략**: 모든 페이지의 메인 컨텐츠는 `max-w-5xl mx-auto px-4` 컨테이너 내부. 홈 Hero 섹션의 입력창은 `max-w-2xl mx-auto`.

---

## 3. 페이지별 상세 설계

### 3.1 홈 페이지 (`/`)

#### ASCII 와이어프레임

```
┌─────────────────────────────────────────────────────────────────────┐
│  [S] Shorts Maker           [홈] [이력]              [☀/🌙 토글]   │  ← SiteHeader
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│                  ── Hero 섹션 ──                                    │
│                                                                     │
│            ⚡ YouTube Shorts 자동화                                  │  ← gradient text, text-4xl md:text-6xl
│         AI가 검색부터 업로드까지 한 번에                             │  ← subtitle, muted-foreground
│                                                                     │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │  🔍  키워드를 입력하세요...                  [Shorts 만들기→] │   │  ← 통합 입력 + 버튼 (inline)
│   └─────────────────────────────────────────────────────────────┘   │  ← border-gradient-brand on focus
│                                                                     │
│   [AI 트렌드]  [K-POP 챌린지]  [주식 뉴스]                          │  ← 예시 키워드 칩 (클릭 → 입력창 채움)
│                                                                     │
│   ⚡ 평균 3분       📹 최대 20개 수집       🤖 AI 스크립트 생성      │  ← 소셜 프루프 3열 그리드
│                                                                     │
│   [고급 옵션 ∨]  ← 기존 showOptions 토글 유지, 하단 펼쳐짐          │
│                                                                     │
├─────────────────────────────────────────────────────────────────────┤
│   ── 최근 작업 ──────────────────────────────────────────────────   │
│                                                                     │
│   ← [JobCard] [JobCard] [JobCard] →   (가로 스크롤, overflow-x-auto) │
│                                                                     │
│   (빈 상태) 일러스트 + "첫 Shorts를 만들어보세요"                    │
│             [AI 트렌드 시작하기] [K-POP 시작하기] [주식 뉴스 시작하기]│
└─────────────────────────────────────────────────────────────────────┘
```

#### 페이지 컴포넌트 (`app/page.tsx`) 변경 방향

현재: `KeywordInput` + `Separator` + `JobList` 단순 나열
변경: Hero 섹션 래퍼 + 통합 `KeywordInput` + 소셜 프루프 + `JobCardList`

```tsx
// 변경 후 app/page.tsx 구조 (의사 코드)
<div className="space-y-16">
  {/* Hero */}
  <section className="pt-16 pb-8 text-center space-y-8">
    <h1 className="text-4xl md:text-6xl font-extrabold tracking-tight">
      <span className="text-gradient-brand">YouTube Shorts</span> 자동화
    </h1>
    <p className="text-muted-foreground text-lg max-w-md mx-auto">
      AI가 검색부터 업로드까지 한 번에
    </p>
    <KeywordInput onSubmit={handleSubmit} isLoading={isCreating} />
    <SocialProof />   {/* 소셜 프루프 3열 */}
  </section>

  {/* 최근 작업 */}
  <section>
    <h2 className="text-base font-semibold mb-4 text-muted-foreground uppercase tracking-wide">
      최근 작업
    </h2>
    <JobCardList jobs={jobs} isLoading={isLoading} onDelete={handleDelete} />
  </section>
</div>
```

#### 소셜 프루프 컴포넌트 (인라인, 별도 파일 불필요)

```tsx
const STATS = [
  { icon: "⚡", label: "평균 처리 시간", value: "3분" },
  { icon: "📹", label: "최대 수집", value: "20개" },
  { icon: "🤖", label: "AI 요약", value: "자동 생성" },
];
// 3열 그리드, 각 항목: icon + value(bold) + label(muted)
```

---

### 3.2 작업 진행 페이지 (`/job/[id]`)

#### ASCII 와이어프레임

**모바일 (375px)**:
```
┌────────────────────────────────────────┐
│  ← 홈으로  /  작업 #abc12345           │  ← breadcrumb
├────────────────────────────────────────┤
│  ─── 전체 진행률 바 ─────────────────  │
│  3 / 7 단계  ·  42%                    │  ← 전체 파이프라인 진행률
│  ████████████░░░░░░░░░░░░░░░░░░░░░░   │  ← gradient progress bar
├────────────────────────────────────────┤
│  ─── 수평 스텝퍼 (모바일용) ──────────  │
│  ●──●──●──○──○──○──○                  │  ← 7단계 도트+라벨
│  검색 다운 AI  편집 썸 스크 업로드      │
├────────────────────────────────────────┤
│  ─── 현재 실행 중 단계 ───────────────  │
│  glass-card                            │
│  [다운로드 중...]   62%                 │
│  ████████████████░░░░░░░░░░░░░░░      │
├────────────────────────────────────────┤
│  ─── 로그 패널 ───────────────────────  │
│  [로그 v]                              │  ← 접기/펼치기 토글
│  > 다운로드 시작: video_1.mp4          │
│  > [ERROR] 자막 추출 실패 ← 빨간색    │
│  > 다운로드 완료: video_2.mp4          │
├────────────────────────────────────────┤
│  ─── 수집된 Shorts ──────────────────  │
│  [썸] [썸] [썸]  ← 가로 스크롤        │
└────────────────────────────────────────┘
```

**데스크탑 (768px+)**:
```
┌──────────────────────────────────────────────────────────────────┐
│  ← 홈으로  /  작업 #abc12345                                     │
├───────────────────┬──────────────────────────────────────────────┤
│  사이드바(w-44)   │  메인 콘텐츠 영역                             │
│  ─────────────   │                                              │
│  ● 검색     완료  │  3 / 7 단계 · 42%  ████████░░░░░░░░░░░       │
│  | ↓              │                                              │
│  ● 다운로드 진행중│  [현재 단계 glass-card]                       │
│  | ↓              │  다운로드 중... 62%  ████████░░░              │
│  ○ AI요약  대기   │                                              │
│  ○ 편집    대기   │  [로그 패널 glass-card]                       │
│  ○ 썸네일  대기   │  > ...로그 라인들...                          │
│  ○ 스크립트대기   │                                              │
│  ○ 업로드  대기   │  [수집된 Shorts 그리드]                        │
│  ─────────────   │                                              │
│  2 / 7 완료       │  (완료 시) ┌──────────────────────────────┐   │
│                   │            │  ✅ 모든 단계 완료!            │   │
│                   │            │  [미리보기 & 업로드 →]         │   │
│                   │            └──────────────────────────────┘   │
└───────────────────┴──────────────────────────────────────────────┘
```

#### 완료 CTA 배너 디자인

```tsx
// allDone === true 일 때 표시
<div className="rounded-xl bg-gradient-brand p-px">
  <div className="rounded-[11px] bg-background p-6 flex items-center justify-between">
    <div>
      <p className="font-semibold text-gradient-brand">모든 단계가 완료되었습니다!</p>
      <p className="text-sm text-muted-foreground mt-1">편집 영상을 확인하고 업로드하세요</p>
    </div>
    <Button asChild size="lg" className="bg-gradient-brand text-white border-0">
      <Link href={`/job/${jobId}/preview`}>미리보기 & 업로드 →</Link>
    </Button>
  </div>
</div>
```

---

### 3.3 미리보기 페이지 (`/job/[id]/preview`)

#### ASCII 와이어프레임

```
┌──────────────────────────────────────────────────────────────────┐
│  ← 진행 상태로 돌아가기                                           │
│  편집 영상 확인                                                    │
├──────────────────────────────┬───────────────────────────────────┤
│  폰 목업 프레임 (9:16)        │  업로드 설정                       │
│                              │                                    │
│  ┌──────────────────────┐    │  제목 *                            │
│  │  ┌─ 노치 ─────────┐  │    │  [자동 생성된 Shorts 제목       ] │
│  │  │ ■ 상태바       │  │    │                                    │
│  │  ├─────────────────┤  │    │  설명                              │
│  │  │                 │  │    │  [이 영상은 Shorts Maker로...   ] │
│  │  │   VIDEO         │  │    │                                    │
│  │  │   PLAYER        │  │    │  태그 (쉼표 구분)                   │
│  │  │   9:16          │  │    │  [Shorts, 자동편집, AI          ] │
│  │  │   (클릭시 재생) │  │    │                                    │
│  │  │                 │  │    │  공개 설정                          │
│  │  │                 │  │    │  ○ 비공개  ● 공개  ○ 예약         │
│  │  ├─────────────────┤  │    │                                    │
│  │  │ ← ◉ →          │  │    │  [YouTube 업로드 →]               │  ← bg-gradient-brand 버튼
│  │  └─────────────────┘  │    │                                    │
│  └──────────────────────┘    │                                    │
│  해상도: 1080×1920  · 58초   │                                    │
├──────────────────────────────┴───────────────────────────────────┤
│  (업로드 완료 상태)                                                │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │  ✅ (pulse animation)  업로드 완료!                        │    │
│  │  YouTube에서 보기 →        홈으로 돌아가기                  │    │
│  └──────────────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────────────┘
```

**폰 목업 프레임 CSS**:
```tsx
// VideoPreview 컴포넌트를 폰 목업으로 감싸는 래퍼
<div className="mx-auto w-[240px] md:w-[280px]">
  {/* 폰 외곽 프레임 */}
  <div className="relative bg-zinc-900 rounded-[2.5rem] p-3 shadow-2xl ring-1 ring-zinc-700">
    {/* 노치 */}
    <div className="absolute top-4 left-1/2 -translate-x-1/2 w-20 h-5 bg-zinc-900 rounded-full z-10" />
    {/* 화면 영역 */}
    <div className="rounded-[2rem] overflow-hidden bg-black aspect-[9/16]">
      <video ... />
    </div>
  </div>
</div>
```

---

### 3.4 이력 페이지 (`/history`)

#### ASCII 와이어프레임

```
┌──────────────────────────────────────────────────────────────────┐
│  [이력 아이콘] 업로드 이력  (12개)                                 │
│                                                                   │
│  ── 필터 칩 ──────────────────────────────────────────────────   │
│  [전체 ×] [완료] [진행중] [오류]      [🔍 키워드 검색...]         │
│                                                                   │
│  ── 최근 3개 (카드 뷰) ───────────────────────────────────────   │
│  ┌──────────────────┐  ┌──────────────────┐  ┌────────────────┐  │
│  │ [썸네일]         │  │ [썸네일]         │  │ [썸네일]       │  │
│  │ AI 트렌드        │  │ K-POP 챌린지     │  │ 주식 뉴스      │  │
│  │ [완료] 2분 전    │  │ [완료] 1시간 전  │  │ [진행중] 지금  │  │
│  │ YouTube →        │  │ YouTube →        │  │ 3/7 단계       │  │
│  └──────────────────┘  └──────────────────┘  └────────────────┘  │
│                                                                   │
│  ── 전체 목록 (테이블 뷰) ────────────────────────────────────   │
│  키워드     상태   생성일        업로드  액션                       │
│  ─────────  ─────  ───────────  ──────  ───                      │
│  AI 트렌드  완료   2026-02-28   링크    [삭제]                     │
│  ...                                                              │
│                                                                   │
│  (빈 상태)                                                        │
│  [일러스트 SVG]                                                   │
│  "아직 작업이 없습니다"                                            │
│  [AI 트렌드 시작하기→]  [K-POP 시작하기→]  [주식 뉴스 시작하기→] │
└──────────────────────────────────────────────────────────────────┘
```

**필터 상태**: `useState<"all"|"done"|"running"|"error">("all")` — 기존 API 인터페이스 변경 없이 프론트에서 클라이언트 필터링

---

## 4. 컴포넌트 상세 설계

### 4.1 KeywordInput — Hero 스타일로 개선

**변경 전**: 폼 상단에 h1 묻힘, 입력+버튼 별도 행, 폼 내부 텍스트 계층

**변경 후**: Hero 섹션 타이틀은 page.tsx로 이동, 입력창은 인라인 버튼 통합

```tsx
// 새 KeywordInput 레이아웃 (className 패턴)
<div className="w-full max-w-2xl mx-auto space-y-4">
  {/* 메인 입력 영역 — 인라인 버튼 */}
  <div className="relative flex items-center rounded-2xl border
                  bg-background shadow-lg
                  focus-within:border-transparent focus-within:border-gradient-brand
                  transition-all duration-200">
    <Search className="absolute left-4 h-5 w-5 text-muted-foreground pointer-events-none" />
    <input
      className="flex-1 h-16 pl-12 pr-4 bg-transparent text-base
                 placeholder:text-muted-foreground/60 outline-none"
      placeholder="키워드를 입력하세요... (예: AI 트렌드, K-POP)"
    />
    <div className="pr-2">
      <Button type="submit" size="lg"
              className="bg-gradient-brand text-white border-0 h-12 px-6
                         hover:opacity-90 transition-opacity">
        {isLoading ? <Loader2 className="animate-spin" /> : <>Shorts 만들기 →</>}
      </Button>
    </div>
  </div>

  {/* 예시 키워드 칩 */}
  <div className="flex gap-2 flex-wrap">
    {["AI 트렌드", "K-POP 챌린지", "주식 뉴스"].map(chip => (
      <button key={chip} type="button"
              onClick={() => setValue("keyword", chip)}
              className="px-3 py-1 rounded-full text-sm border
                         hover:border-brand-from hover:text-brand-from
                         transition-colors">
        {chip}
      </button>
    ))}
  </div>

  {/* 고급 옵션 토글 — 기존 방식 유지 */}
  <button onClick={() => setShowOptions(v => !v)}
          className="flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
    {showOptions ? <ChevronUp /> : <ChevronDown />} 고급 옵션
  </button>

  {/* 옵션 패널 — 기존 Select 그대로 */}
  {showOptions && (
    <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-4 rounded-xl
                    border bg-muted/30">
      {/* ... 기존 Select 6개 그대로 ... */}
    </div>
  )}
</div>
```

**다크 모드**: `bg-background`, `border`, `text-muted-foreground` 모두 CSS 변수 기반 → 자동 적용

---

### 4.2 JobList → JobCardList — 가로 스크롤 카드

**변경 전**: `space-y-3` 세로 리스트, 텍스트+미니 도트 플로우

**변경 후**: 가로 스크롤 카드 그리드 (홈 페이지), 세로 리스트는 이력 페이지에서 테이블로

```tsx
// JobCardList (홈 페이지용 — 가로 스크롤)
<div className="flex gap-4 overflow-x-auto pb-4 snap-x snap-mandatory
                scrollbar-hide">
  {jobs.slice(0, 6).map(job => (
    <JobCard key={job.id} job={job} onDelete={onDelete} />
  ))}
</div>

// JobCard 단일 카드
<Link href={`/job/${job.id}`}
      className="flex-none w-64 snap-start rounded-xl border p-4
                 hover:shadow-md transition-all duration-200
                 hover:border-transparent hover:bg-muted/30
                 group">
  {/* 상단: 상태 배지 */}
  <div className="flex items-center justify-between mb-3">
    <StatusBadge status={job.status} />
    <span className="text-xs text-muted-foreground">{formatDate(job.createdAt)}</span>
  </div>

  {/* 키워드 */}
  <p className="font-semibold truncate mb-2">{job.keyword}</p>

  {/* 미니 워크플로우 */}
  <MiniWorkflow status={job.status} />

  {/* 완료 시 YouTube 링크 */}
  {job.status === "done" && job.youtubeUrl && (
    <ExternalLink className="mt-3 text-brand-from" />
  )}
</Link>
```

**StatusBadge 통합 컴포넌트**:

```tsx
// 기존 statusConfig 객체를 컴포넌트로 추출
const STATUS_CONFIG = {
  pending:   { label: "대기중",  classes: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400" },
  running:   { label: "진행중",  classes: "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400" },
  done:      { label: "완료",    classes: "badge-done" },           // 그라디언트 배지
  completed: { label: "완료",    classes: "badge-done" },
  error:     { label: "오류",    classes: "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400" },
};
```

**빈 상태 (EmptyState)**:
```tsx
<div className="py-16 flex flex-col items-center gap-6 text-center">
  {/* SVG 일러스트 또는 이모지 */}
  <div className="text-6xl">🎬</div>
  <div>
    <p className="font-semibold text-lg">아직 작업이 없습니다</p>
    <p className="text-muted-foreground text-sm mt-1">키워드를 입력해 첫 Shorts를 만들어보세요</p>
  </div>
  <div className="flex gap-2 flex-wrap justify-center">
    {["AI 트렌드", "K-POP 챌린지", "주식 뉴스"].map(keyword => (
      <Button key={keyword} variant="outline" size="sm"
              onClick={() => handleSuggest(keyword)}>
        {keyword} →
      </Button>
    ))}
  </div>
</div>
```

---

### 4.3 WorkflowProgress — 전체 진행률 바 + 로그 패널 개선

**변경 전**:
- 현재 스텝에만 Progress 바
- 로그: h-36 고정, raw 텍스트
- 전체 진행률 상단 없음

**변경 후**:

```tsx
// WorkflowProgress 새 레이아웃
<div className={cn("space-y-4", className)}>

  {/* 1. 전체 진행률 바 */}
  <OverallProgressBar steps={steps} />

  {/* 2. 수평 스텝퍼 (모바일에서도 표시) */}
  <div className={stepperClassName}>
    <HorizontalStepper steps={steps} />
  </div>

  {/* 3. 현재 실행 중 단계 — glass-card */}
  {runningStep && (
    <div className="glass-card rounded-xl p-4 space-y-2">
      <div className="flex justify-between items-center">
        <span className="font-medium text-sm flex items-center gap-2">
          <Loader2 className="h-4 w-4 animate-spin text-status-running" />
          {runningStep.label}
          <span className="text-muted-foreground font-normal">
            {runningStep.message ?? "처리 중..."}
          </span>
        </span>
        {runningStep.progress !== undefined && (
          <span className="font-mono text-sm">{runningStep.progress}%</span>
        )}
      </div>
      {runningStep.progress !== undefined && (
        <div className="h-1.5 rounded-full bg-muted overflow-hidden">
          <div className="h-full bg-gradient-progress rounded-full transition-all"
               style={{ width: `${runningStep.progress}%` }} />
        </div>
      )}
    </div>
  )}

  {/* 4. 로그 패널 — 접기/펼치기 + 에러 강조 */}
  {logs.length > 0 && (
    <LogPanel logs={logs} />
  )}
</div>
```

**OverallProgressBar 서브컴포넌트**:
```tsx
function OverallProgressBar({ steps }: { steps: WorkflowStep[] }) {
  const doneCount = steps.filter(s => s.status === "done").length;
  const pct = Math.round((doneCount / steps.length) * 100);

  return (
    <div className="space-y-1.5">
      <div className="flex justify-between text-xs text-muted-foreground">
        <span>{doneCount} / {steps.length} 단계</span>
        <span>{pct}%</span>
      </div>
      <div className="h-2 rounded-full bg-muted overflow-hidden">
        <div className="h-full bg-gradient-progress rounded-full transition-all duration-500"
             style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
```

**LogPanel 서브컴포넌트**:
```tsx
function LogPanel({ logs }: { logs: string[] }) {
  const [collapsed, setCollapsed] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  // 새 로그 자동 스크롤
  useEffect(() => {
    if (!collapsed) bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs, collapsed]);

  return (
    <div className="glass-card rounded-xl overflow-hidden">
      <button
        onClick={() => setCollapsed(v => !v)}
        className="w-full px-4 py-2 border-b flex items-center justify-between
                   text-xs font-semibold text-muted-foreground
                   hover:bg-muted/30 transition-colors">
        <span>로그</span>
        {collapsed ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronUp className="h-3.5 w-3.5" />}
      </button>
      {!collapsed && (
        <div className="h-40 overflow-y-auto p-4 space-y-1 font-mono text-xs">
          {logs.map((line, i) => (
            <div key={i}
                 className={cn(
                   "animate-slide-in-log",
                   line.toLowerCase().includes("error") || line.toLowerCase().includes("오류")
                     ? "text-status-error"
                     : "text-muted-foreground"
                 )}>
              {line}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>
      )}
    </div>
  );
}
```

---

### 4.4 WorkflowSidebar — 모바일 대응

**변경 전**: `hidden md:block` — 모바일에서 완전 숨김

**변경 후**: 모바일에서는 `WorkflowProgress` 내 `HorizontalStepper`가 대체. 사이드바는 `md:block` 유지하되, 스타일을 `glass-card`로 업그레이드

```tsx
// WorkflowSidebar — 다크 모드 & glass-card 적용
<aside className="w-44 shrink-0 hidden md:block">
  <div className="sticky top-20 glass-card rounded-xl p-4">
    {/* 기존 스텝 렌더링 유지, 스타일만 변경 */}
    <p className="text-xs font-semibold text-muted-foreground mb-4 uppercase tracking-wide">
      진행 상태
    </p>
    {/* ... steps 렌더링 기존 구조 유지 ... */}

    {/* 전체 진행률 — 사이드바 하단 */}
    <div className="border-t pt-3 mt-1">
      <OverallProgressBar steps={steps} />   {/* 공유 서브컴포넌트 */}
    </div>
  </div>
</aside>
```

**모바일 스텝퍼** (`HorizontalStepper`): `WorkflowProgress` 내에 포함되어 `md:hidden` 클래스로 데스크탑에서 숨김

---

## 5. 애니메이션 정의

### 5.1 Tailwind keyframes 추가 (`tailwind.config.ts`)

```ts
keyframes: {
  // 페이지 진입 fade + slide-up
  "fade-in-up": {
    "0%":   { opacity: "0", transform: "translateY(16px)" },
    "100%": { opacity: "1", transform: "translateY(0)" },
  },
  // 로그 라인 slide-in (좌→우)
  "slide-in-log": {
    "0%":   { opacity: "0", transform: "translateX(-8px)" },
    "100%": { opacity: "1", transform: "translateX(0)" },
  },
  // 완료 체크마크 draw
  "check-draw": {
    "0%":   { strokeDashoffset: "100" },
    "100%": { strokeDashoffset: "0" },
  },
  // 완료 배지 pulse glow
  "glow-pulse": {
    "0%, 100%": { boxShadow: "0 0 8px hsl(var(--brand-from) / 0.3)" },
    "50%":      { boxShadow: "0 0 20px hsl(var(--brand-from) / 0.6)" },
  },
  // 카드 진입
  "card-in": {
    "0%":   { opacity: "0", transform: "scale(0.96)" },
    "100%": { opacity: "1", transform: "scale(1)" },
  },
},
animation: {
  "fade-in-up":   "fade-in-up 0.4s ease-out",
  "slide-in-log": "slide-in-log 0.2s ease-out",
  "check-draw":   "check-draw 0.4s ease-in-out",
  "glow-pulse":   "glow-pulse 2s ease-in-out infinite",
  "card-in":      "card-in 0.3s ease-out",
},
```

### 5.2 페이지 전환 (framer-motion)

```tsx
// app/layout.tsx 의 <main> 을 MotionMain 으로 교체
// 또는 각 page.tsx 루트 div에 적용

import { motion } from "framer-motion";

const pageVariants = {
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.3, ease: "easeOut" } },
  exit:    { opacity: 0, y: -8, transition: { duration: 0.2 } },
};

// 각 page.tsx 루트 div 대신:
<motion.div variants={pageVariants} initial="initial" animate="animate">
  {/* 페이지 콘텐츠 */}
</motion.div>
```

### 5.3 작업 완료 confetti (선택)

```tsx
// framer-motion AnimatePresence + confetti 라이브러리 사용
// 또는 canvas-confetti (npm install canvas-confetti)

// allDone 변경 감지 시 트리거
useEffect(() => {
  if (allDone) {
    import("canvas-confetti").then(confetti => {
      confetti.default({
        particleCount: 80,
        spread: 60,
        origin: { y: 0.6 },
        colors: ["#6366f1", "#8b5cf6", "#a78bfa"],
      });
    });
  }
}, [allDone]);
```

### 5.4 스텝 완료 체크마크 애니메이션

```tsx
// WorkflowSidebar 또는 HorizontalStepper 내 완료 아이콘 교체
{step.status === "done" && (
  <motion.div
    initial={{ scale: 0, opacity: 0 }}
    animate={{ scale: 1, opacity: 1 }}
    transition={{ type: "spring", stiffness: 300, damping: 20 }}
  >
    <CheckCircle2 className="h-5 w-5 text-status-done" />
  </motion.div>
)}
```

### 5.5 JobCard 진입 애니메이션

```tsx
// JobCardList에서 staggerChildren 적용
const containerVariants = {
  animate: { transition: { staggerChildren: 0.06 } },
};
const itemVariants = {
  initial: { opacity: 0, x: 16 },
  animate: { opacity: 1, x: 0, transition: { duration: 0.3 } },
};

<motion.div className="flex gap-4 overflow-x-auto" variants={containerVariants} animate="animate">
  {jobs.map(job => (
    <motion.div key={job.id} variants={itemVariants}>
      <JobCard job={job} />
    </motion.div>
  ))}
</motion.div>
```

---

## 6. 구현 체크리스트

개발자가 순서대로 따라할 수 있는 구현 단계.

### Phase 1 — 기반 설정 (Do-1)

- [ ] `npm install next-themes framer-motion canvas-confetti`
- [ ] `npm install --save-dev @types/canvas-confetti`
- [ ] `globals.css` 교체 (섹션 1.1 CSS 변수 전체)
- [ ] `tailwind.config.ts` — colors, keyframes, animation 추가 (섹션 1.2, 5.1)
- [ ] `app/providers.tsx` — `ThemeProvider` 추가 (섹션 2.1)
- [ ] `components/theme-toggle.tsx` 생성 — Sun/Moon 토글 버튼
- [ ] `components/site-header.tsx` 생성 — 로고 + 네비 + ThemeToggle
- [ ] `app/layout.tsx` — `SiteHeader` 사용, `html`에 `suppressHydrationWarning` 추가

### Phase 2 — 홈 페이지 개선 (Do-2)

- [ ] `components/keyword-input.tsx` — Hero 스타일 입력창 (인라인 버튼, 예시 칩, 섹션 4.1)
- [ ] `app/page.tsx` — h1을 페이지로 이동, Hero 섹션 래퍼, SocialProof 추가
- [ ] `components/job-card.tsx` 생성 — 단일 카드 컴포넌트 (섹션 4.2)
- [ ] `components/job-card-list.tsx` 생성 — 가로 스크롤 + 빈 상태 (섹션 4.2)
- [ ] `app/page.tsx` — `JobList` → `JobCardList` 교체
- [ ] `components/status-badge.tsx` 생성 — 통합 상태 배지 컴포넌트

### Phase 3 — 작업 진행 페이지 개선 (Do-3)

- [ ] `components/workflow-progress.tsx` — `OverallProgressBar` 서브컴포넌트 추가 (섹션 4.3)
- [ ] `components/workflow-progress.tsx` — `LogPanel` 서브컴포넌트 (접기/펼치기, 에러 강조, 자동 스크롤)
- [ ] `components/workflow-progress.tsx` — `HorizontalStepper` (모바일 표시, `md:hidden`)
- [ ] `components/workflow-sidebar.tsx` — `glass-card` 스타일 적용, `OverallProgressBar` 추가
- [ ] `app/job/[id]/page.tsx` — 완료 CTA 배너 추가 (섹션 3.2 그라디언트 배너)
- [ ] `app/job/[id]/page.tsx` — confetti 트리거 (섹션 5.3, allDone 시)

### Phase 4 — 미리보기 페이지 개선 (Do-4)

- [ ] `components/video-preview.tsx` — 폰 목업 프레임 래퍼 추가 (섹션 3.3)
- [ ] `app/job/[id]/preview/page.tsx` — 업로드 완료 상태 pulse 애니메이션 (framer-motion)
- [ ] `components/upload-form.tsx` — CTA 버튼 `bg-gradient-brand` 스타일 적용

### Phase 5 — 이력 페이지 개선 (Do-5)

- [ ] `app/history/page.tsx` — 필터 칩 상태 추가, 클라이언트 필터링
- [ ] `components/history-table.tsx` — 최근 3개 카드 뷰 + 나머지 테이블 혼합
- [ ] `components/history-table.tsx` — 빈 상태 디자인 (일러스트 + 예시 키워드 CTA)

### Phase 6 — 마무리 QA

- [ ] Lighthouse 접근성 점수 ≥ 90 확인
- [ ] Mobile Chrome DevTools 375px 전체 플로우 QA
- [ ] 다크/라이트 전환 모든 페이지 색 깨짐 없음 확인
- [ ] 키보드 네비게이션 (Tab 순서, focus ring) 확인
- [ ] `next-themes` hydration mismatch 없음 확인 (`suppressHydrationWarning`)

---

## 부록 — 파일별 변경 영향 요약

| 파일 | 변경 유형 | 핵심 변경 내용 |
|------|----------|--------------|
| `app/globals.css` | 교체 | CSS 변수 확장, 유틸리티 클래스 추가 |
| `tailwind.config.ts` | 수정 | colors, keyframes, animation 추가 |
| `app/providers.tsx` | 수정 | ThemeProvider 추가 |
| `app/layout.tsx` | 수정 | SiteHeader 사용, suppressHydrationWarning |
| `app/page.tsx` | 수정 | Hero 섹션, JobCardList 교체 |
| `app/job/[id]/page.tsx` | 수정 | 완료 CTA 배너, confetti |
| `app/job/[id]/preview/page.tsx` | 수정 | 폰 목업 참조, 완료 애니메이션 |
| `app/history/page.tsx` | 수정 | 필터 칩 상태 |
| `components/keyword-input.tsx` | 수정 | Hero 스타일, 인라인 버튼, 예시 칩 |
| `components/workflow-progress.tsx` | 수정 | 전체 진행률 바, LogPanel, HorizontalStepper |
| `components/workflow-sidebar.tsx` | 수정 | glass-card, OverallProgressBar |
| `components/history-table.tsx` | 수정 | 카드+테이블 혼합, 빈 상태 |
| `components/video-preview.tsx` | 수정 | 폰 목업 프레임 래퍼 |
| `components/site-header.tsx` | 신규 | 헤더 + ThemeToggle |
| `components/theme-toggle.tsx` | 신규 | next-themes 토글 버튼 |
| `components/job-card.tsx` | 신규 | 단일 JobCard |
| `components/job-card-list.tsx` | 신규 | 가로 스크롤 + 빈 상태 |
| `components/status-badge.tsx` | 신규 | 통합 상태 배지 |

**변경하지 않는 파일** (기능 인터페이스 유지):
- `hooks/use-job-stream.ts`
- `hooks/use-create-job.ts`
- `hooks/use-history.ts`
- `store/job-store.ts`
- `lib/api-client.ts`
- `lib/query-client.ts`
- `types/index.ts`
