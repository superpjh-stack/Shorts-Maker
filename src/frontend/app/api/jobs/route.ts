import { NextRequest, NextResponse } from "next/server";

const FASTAPI_URL = process.env.FASTAPI_URL ?? "http://localhost:8000";

// POST /api/jobs - 새 작업 생성 (FastAPI 프록시)
export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const res = await fetch(`${FASTAPI_URL}/api/jobs`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });

    if (!res.ok) {
      const error = await res.text();
      return NextResponse.json({ error }, { status: res.status });
    }

    const data = await res.json();
    return NextResponse.json(data);
  } catch (err) {
    return NextResponse.json(
      { error: "백엔드 연결 실패" },
      { status: 503 }
    );
  }
}

// GET /api/jobs - 최근 작업 목록
export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url);
  const limit = searchParams.get("limit") ?? "10";

  try {
    const res = await fetch(`${FASTAPI_URL}/api/jobs?limit=${limit}`);
    if (!res.ok) {
      return NextResponse.json({ error: "조회 실패" }, { status: res.status });
    }
    const data = await res.json();
    return NextResponse.json(data);
  } catch {
    return NextResponse.json(
      { error: "백엔드 연결 실패" },
      { status: 503 }
    );
  }
}
