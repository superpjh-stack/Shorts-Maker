import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./hooks/**/*.{ts,tsx}",
    "./store/**/*.{ts,tsx}",
  ],
  theme: {
    container: {
      center: true,
      padding: "2rem",
      screens: {
        "2xl": "1400px",
      },
    },
    extend: {
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
        brand: {
          from: "hsl(var(--brand-from))",
          to: "hsl(var(--brand-to))",
        },
        status: {
          pending: "hsl(var(--status-pending))",
          running: "hsl(var(--status-running))",
          done: "hsl(var(--status-done))",
          error: "hsl(var(--status-error))",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" },
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" },
        },
        "fade-in-up": {
          "0%": { opacity: "0", transform: "translateY(16px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        "slide-in-log": {
          "0%": { opacity: "0", transform: "translateX(-8px)" },
          "100%": { opacity: "1", transform: "translateX(0)" },
        },
        "glow-pulse": {
          "0%, 100%": { boxShadow: "0 0 8px hsl(var(--brand-from) / 0.3)" },
          "50%": { boxShadow: "0 0 20px hsl(var(--brand-from) / 0.6)" },
        },
        "card-in": {
          "0%": { opacity: "0", transform: "scale(0.96)" },
          "100%": { opacity: "1", transform: "scale(1)" },
        },
        "bee-wings": {
          "0%, 100%": { transform: "scaleY(1)" },
          "50%": { transform: "scaleY(0.3)" },
        },
        "flower-pulse": {
          "0%": { boxShadow: "0 0 0 0 hsl(var(--brand-from) / 0.4)" },
          "70%": { boxShadow: "0 0 0 10px hsl(var(--brand-from) / 0)" },
          "100%": { boxShadow: "0 0 0 0 hsl(var(--brand-from) / 0)" },
        },
        "check-draw": {
          "0%": { strokeDashoffset: "100" },
          "100%": { strokeDashoffset: "0" },
        },
        "error-shake": {
          "0%, 100%": { transform: "translateX(0)" },
          "20%": { transform: "translateX(-6px)" },
          "60%": { transform: "translateX(6px)" },
          "80%": { transform: "translateX(-4px)" },
        },
      },
      animation: {
        "accordion-down": "accordion-down 0.2s ease-out",
        "accordion-up": "accordion-up 0.2s ease-out",
        "fade-in-up": "fade-in-up 0.4s ease-out",
        "slide-in-log": "slide-in-log 0.2s ease-out",
        "glow-pulse": "glow-pulse 2s ease-in-out infinite",
        "card-in": "card-in 0.3s ease-out",
        "bee-wings": "bee-wings 0.15s ease-in-out infinite",
        "flower-pulse": "flower-pulse 2s ease-in-out infinite",
        "check-draw": "check-draw 0.4s ease-out forwards",
        "error-shake": "error-shake 0.5s ease-out",
      },
    },
  },
  plugins: [],
};

export default config;
