import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  // Emits a self-contained server bundle with only the modules actually imported, so the runtime
  // image carries no build toolchain. `frontend/Dockerfile` copies `.next/standalone`.
  output: "standalone",
};

export default config;
