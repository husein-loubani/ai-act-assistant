import type { NextConfig } from "next";

const config: NextConfig = {
  // The API is served from the same address as the pages, so the browser needs no CORS and
  // the server never has to be opened to other origins.
  async rewrites() {
    const api = process.env.API_URL ?? "http://127.0.0.1:8020";
    return [{ source: "/api/:path*", destination: `${api}/api/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "same-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Permissions-Policy", value: "camera=(), geolocation=(), microphone=(self)" },
        ],
      },
    ];
  },
  // Next.js would otherwise write instructions for coding assistants into the project.
  agentRules: false,
  // The first recording downloads the speech model, which takes longer than the usual 30 s.
  experimental: { agentUpgrade: false, proxyTimeout: 300_000 },
  turbopack: { root: import.meta.dirname },
};

export default config;
