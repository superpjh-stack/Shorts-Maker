import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: false, // SSE 연결 안정성을 위해 비활성화 (Strict Mode는 개발 환경에서 useEffect를 2번 실행)
  async rewrites() {
    return [
      {
        source: "/api/backend/:path*",
        destination: `${process.env.FASTAPI_URL ?? "http://localhost:8000"}/:path*`,
      },
    ];
  },
  images: {
    remotePatterns: [
      {
        protocol: "https",
        hostname: "i.ytimg.com",
      },
      {
        protocol: "https",
        hostname: "img.youtube.com",
      },
    ],
  },
};

export default nextConfig;
