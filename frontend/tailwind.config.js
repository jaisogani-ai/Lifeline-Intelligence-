/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        idbi: {
          // Design language from LIFELINE.dc.html
          ink: "#0A0F1E", // darkest — command strip, fraud, dark panels
          navy: "#0F172A", // primary text / dark accents
          blue: "#1E3A8A", // primary brand — buttons, active, accents
          bright: "#3B5BDB", // hover / bright accent
          accent: "#3B5BDB",
          muted: "#64748B", // secondary text
          faint: "#94A3B8", // tertiary text
          line: "rgba(15,23,42,0.08)", // hairline border
          bg: "#FAFBFD", // app background
        },
        health: {
          green: "#059669",
          amber: "#D97706",
          red: "#B91C1C",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["Fraunces", "ui-serif", "Georgia", "serif"],
        mono: ["'JetBrains Mono'", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      borderRadius: {
        card: "10px",
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.06)",
        cardHover: "0 4px 16px rgba(15, 23, 42, 0.08)",
      },
      keyframes: {
        pulseRed: {
          "0%, 100%": { boxShadow: "0 0 0 0 rgba(185, 28, 28, 0.35)" },
          "50%": { boxShadow: "0 0 0 10px rgba(185, 28, 28, 0)" },
        },
        marching: {
          to: { strokeDashoffset: "-28" },
        },
        fadeIn: {
          from: { opacity: 0, transform: "translateY(8px)" },
          to: { opacity: 1, transform: "translateY(0)" },
        },
        pop: {
          from: { opacity: 0, transform: "scale(0.8)" },
          to: { opacity: 1, transform: "scale(1)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-420px 0" },
          "100%": { backgroundPosition: "420px 0" },
        },
      },
      animation: {
        pulseRed: "pulseRed 2s ease-in-out infinite",
        marching: "marching 1.2s linear infinite",
        fadeIn: "fadeIn 0.4s cubic-bezier(0.16,1,0.3,1)",
        pop: "pop 0.2s cubic-bezier(0.16,1,0.3,1)",
      },
    },
  },
  plugins: [],
};
