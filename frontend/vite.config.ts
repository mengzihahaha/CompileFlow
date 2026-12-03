import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const backendTarget = env.VITE_BACKEND_PROXY || "http://localhost:8000";

  return {
    plugins: [react()],
    optimizeDeps: {
      include: ["react-markdown", "remark-gfm", "remark-math", "rehype-katex"],
    },
    server: {
      host: true,
      port: 5173,
      watch: {
        usePolling: true,
      },
      proxy: {
        "/ws": {
          target: backendTarget.replace(/^http/, "ws"),
          ws: true,
        },
        "/api": {
          target: backendTarget,
        },
      },
    },
  };
});
