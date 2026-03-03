import { NextRequest, NextResponse } from "next/server";

const FASTAPI_URL = process.env.FASTAPI_URL ?? "http://localhost:8000";

// GET /api/jobs/[id]
export async function GET(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: jobId } = await params;

  try {
    const res = await fetch(`${FASTAPI_URL}/api/jobs/${jobId}`);
    if (!res.ok) {
      return NextResponse.json({ error: "작업을 찾을 수 없습니다." }, { status: res.status });
    }
    const data = await res.json();
    return NextResponse.json(data);
  } catch {
    return NextResponse.json({ error: "백엔드 연결 실패" }, { status: 503 });
  }
}

// DELETE /api/jobs/[id]
export async function DELETE(
  _request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: jobId } = await params;

  try {
    const res = await fetch(`${FASTAPI_URL}/api/jobs/${jobId}`, { method: "DELETE" });
    if (!res.ok) {
      return NextResponse.json({ error: "삭제 실패" }, { status: res.status });
    }
    return new NextResponse(null, { status: 204 });
  } catch {
    return NextResponse.json({ error: "백엔드 연결 실패" }, { status: 503 });
  }
}
