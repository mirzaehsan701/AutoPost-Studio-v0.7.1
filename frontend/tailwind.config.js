/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17211b",
        canvas: "#f5f7f3",
        brand: {
          50: "#effbf4",
          100: "#daf4e3",
          500: "#28a866",
          600: "#1b8a52",
          700: "#176f44"
        }
      },
      boxShadow: {
        card: "0 1px 2px rgba(23,33,27,.04), 0 12px 30px rgba(23,33,27,.05)"
      }
    }
  },
  plugins: []
};
