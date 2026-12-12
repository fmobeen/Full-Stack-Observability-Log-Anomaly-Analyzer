/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#090d16",
        panel: "#111827",
        border: "#202b3d",
        muted: "#8491a7",
        accent: "#48d6b5"
      }
    }
  },
  plugins: []
};
