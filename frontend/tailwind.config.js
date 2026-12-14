/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: {
          50: '#F1FAFA',
          100: '#DFF3F4',
          200: '#C0E8EB',
          300: '#93D6DC',
          400: '#5BBCC6',
          500: '#2E9FAB',
          600: '#1B8391',
          700: '#176A77',
          800: '#155560',
          900: '#103F49',
          950: '#0A2C34',
        },
        sage: {
          50: '#F6F8F3',
          100: '#EDF4EE',
          200: '#DFEBE0',
          300: '#C6DCC9',
          400: '#A6C6AC',
        },
        brand: '#12A6B8',
        bone: '#FBFAF6',
        cream: '#F2F4EF',
        ink: '#16292B',
        muted: '#5D7073',
        gold: '#C7A15A',
      },
      fontFamily: {
        sans: ['"Instrument Sans Variable"', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['"Fraunces Variable"', 'Georgia', 'serif'],
      },
      boxShadow: {
        soft: '0 24px 60px -32px rgba(10, 61, 50, 0.28)',
        lift: '0 32px 80px -40px rgba(10, 61, 50, 0.35)',
      },
      borderRadius: {
        '4xl': '2rem',
        '5xl': '2.75rem',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(14px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
      },
      animation: {
        'fade-up': 'fade-up 0.7s cubic-bezier(0.22, 1, 0.36, 1) both',
        'fade-in': 'fade-in 0.5s ease-out both',
      },
    },
  },
  plugins: [],
}
