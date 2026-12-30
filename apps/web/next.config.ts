import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  transpilePackages: ["@lecture/design-system", "@lecture/subject-packs"],
  // Trang học sinh có token trong đường dẫn: không để lọt qua Referer hay vào máy tìm kiếm.
  async headers() {
    return [
      {
        source: "/s/:path*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Robots-Tag", value: "noindex, nofollow" },
        ],
      },
    ];
  },
};

export default nextConfig;
