import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  transpilePackages: ["@fleetpilot/shared"],
};

export default nextConfig;
