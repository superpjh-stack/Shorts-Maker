import { NextResponse } from "next/server";

const FASTAPI_URL = process.env.FASTAPI_URL ?? "http://localhost:8000";

// GET /api/history
export async function GET() {
  try {
    const res = await fetch(`${FASTAPI_URL}/api/history`);
    if (!res.ok) {
      return NextResponse.json({ error: "이력 조회 실패" }, { status: res.status });
    }
    const data = await res.json();
    return NextResponse.json(data);
  } catch {
    return NextResponse.json({ error: "백엔드 연결 실패" }, { status: 503 });
  }
}
