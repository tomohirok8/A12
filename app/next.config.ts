import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // 教材はリポジトリ直下の content/ から読み込む
  outputFileTracingRoot: new URL("..", import.meta.url).pathname,
};

export default nextConfig;
