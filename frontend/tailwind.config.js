/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        joveo: {
          purple: "#5546C7",
          violet: "#40338F",
          lavender: "#EFEDFA",
          surface: "#F7F5FF",
          ink: "#242238",
          muted: "#77758B",
          border: "#E9E7F1",
          teal: "#17A897",
        },
        brand: {
          50: "#F7F5FF",
          100: "#EFEDFA",
          200: "#DCD7F5",
          500: "#6B5CE7",
          600: "#5546C7",
          700: "#40338F",
        },
      },
    },
  },
  plugins: [],
};
