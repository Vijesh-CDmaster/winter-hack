import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        bg: "var(--color-bg)",
        surface: "var(--color-surface)",
        "surface-soft": "var(--color-surface-soft)",
        primary: "var(--color-primary)",
        navy: "var(--color-text)",
        "navy-muted": "var(--color-text-muted)",
        glacier: "var(--color-glacier)",
        amber: "var(--color-amber)",
        border: "var(--color-border)",
        "risk-unknown": "var(--risk-unknown)",
        "risk-stable": "var(--risk-stable)",
        "risk-watch": "var(--risk-watch)",
        "risk-urgent": "var(--risk-urgent)",
        "risk-critical": "var(--risk-critical)",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "Plus Jakarta Sans", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "JetBrains Mono", "ui-monospace", "monospace"],
      },
      borderRadius: {
        card: "14px",
        pill: "9999px",
      },
      boxShadow: {
        soft: "0 4px 20px -4px rgba(18, 38, 63, 0.08), 0 1px 3px rgba(18, 38, 63, 0.05)",
        card: "0 8px 28px -8px rgba(18, 38, 63, 0.10)",
      },
    },
  },
  plugins: [],
};

export default config;
