import { NextRequest } from "next/server";

// Next.js 15: force-dynamic prevents response caching for streaming routes
export const dynamic = "force-dynamic";

const FASTAPI_URL = process.env.FASTAPI_URL ?? "http://localhost:8000";

// GET /api/jobs/[id]/stream — FastAPI SSE 프록시
export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: jobId } = await params;

  let fastapiRes: Response;
  try {
    fastapiRes = await fetch(`${FASTAPI_URL}/jobs/${jobId}/stream`, {
      headers: { Accept: "text/event-stream", "Cache-Control": "no-cache" },
      // Prevent Next.js from caching or buffering this response
      cache: "no-store",
    });
  } catch {
    const errorPayload = JSON.stringify({
      type: "error",
      step: "connection",
      message: "백엔드 서버에 연결할 수 없습니다.",
    });
    return new Response(`data: ${errorPayload}\n\n`, {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    });
  }

  if (!fastapiRes.ok || !fastapiRes.body) {
    return new Response(null, { status: fastapiRes.status });
  }

  // Pipe the FastAPI SSE body directly — avoids ReadableStream buffering issues
  return new Response(fastapiRes.body, {
    status: 200,
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}
