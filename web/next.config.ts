import type { NextConfig } from "next";

// Every screen lives behind the hash on one page, so the export runs from any folder on any host.
const config: NextConfig = {
  output: "export",
  assetPrefix: process.env.NODE_ENV === "production" ? "." : undefined,
  env: { NEXT_PUBLIC_BASE_PATH: "." },
};

export default config;
