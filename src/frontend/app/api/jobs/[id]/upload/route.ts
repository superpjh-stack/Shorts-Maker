import { NextRequest, NextResponse } from "next/server";

const FASTAPI_URL = process.env.FASTAPI_URL ?? "http://localhost:8000";

// POST /api/jobs/[id]/upload
export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: jobId } = await params;

  try {
    const body = await request.json();
    const res = await fetch(`${FASTAPI_URL}/api/jobs/${jobId}/upload`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    if (!res.ok) {
      const error = await res.text();
      return NextResponse.json({ error }, { status: res.status });
    }

    const data = await res.json() as { youtube_id?: string | null; [key: string]: unknown };
    // youtube_id → youtubeUrl 변환
    const youtubeUrl = data.youtube_id
      ? `https://www.youtube.com/watch?v=${data.youtube_id}`
      : null;
    return NextResponse.json({ ...data, youtubeUrl });
  } catch {
    return NextResponse.json({ error: "백엔드 연결 실패" }, { status: 503 });
  }
}
