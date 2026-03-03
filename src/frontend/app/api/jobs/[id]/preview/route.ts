import { NextRequest } from "next/server";

const FASTAPI_URL = process.env.FASTAPI_URL ?? "http://localhost:8000";

// GET /api/jobs/[id]/preview - 편집 완료 MP4 영상 스트리밍 프록시
export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: jobId } = await params;

  let fastapiRes: Response;
  try {
    fastapiRes = await fetch(`${FASTAPI_URL}/api/jobs/${jobId}/preview`, {
      headers: { Accept: "video/mp4, video/*, */*" },
    });
  } catch {
    return new Response("백엔드 서버에 연결할 수 없습니다.", { status: 502 });
  }

  if (!fastapiRes.ok) {
    return new Response(await fastapiRes.text(), { status: fastapiRes.status });
  }

  // Stream the video body to the browser
  return new Response(fastapiRes.body, {
    status: 200,
    headers: {
      "Content-Type": fastapiRes.headers.get("Content-Type") ?? "video/mp4",
      "Content-Length": fastapiRes.headers.get("Content-Length") ?? "",
      "Accept-Ranges": "bytes",
      "Cache-Control": "no-cache",
    },
  });
}
