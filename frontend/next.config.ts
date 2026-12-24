import type { NextConfig } from "next";

// "export" builds plain files into frontend/out, which the Python API serves itself.
const config: NextConfig = { output: "export", trailingSlash: true };

export default config;
