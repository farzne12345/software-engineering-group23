tailwind.config = {
  theme: {
    extend: {
      fontFamily: {
        sans: ['Vazirmatn', 'system-ui', 'sans-serif'],
      },
      colors: {
        brand: {
          50: '#eef2ff',
          100: '#e0e7ff',
          200: '#c7d2fe',
          300: '#a5b4fc',
          400: '#818cf8',
          500: '#6366f1',
          600: '#4f46e5',
          700: '#4338ca',
          800: '#3730a3',
          900: '#312e81',
        }
      },
      boxShadow: {
        'glass': '0 8px 32px 0 rgba(31, 38, 135, 0.07)',
        'glass-hover': '0 16px 40px 0 rgba(99, 102, 241, 0.12)',
        'subtle': '0 2px 10px rgba(0, 0, 0, 0.03)',
        'glow': '0 0 25px rgba(99, 102, 241, 0.35)',
      }
    }
  }
}
