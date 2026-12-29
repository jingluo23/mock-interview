/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        // 暖琥珀品牌色（纯色，无渐变、无紫色）
        brand: {
          50: '#fdf8ef',
          100: '#f9edd6',
          200: '#f4dfb4',
          300: '#f0c98c',
          400: '#ecb45f',
          500: '#e8a33d',
          600: '#c9822a',
          700: '#a5661f',
          800: '#87531e',
          900: '#6f441d',
        },
      },
      fontFamily: {
        sans: [
          'Inter',
          'system-ui',
          '-apple-system',
          'PingFang SC',
          'Hiragino Sans GB',
          'Microsoft YaHei',
          'sans-serif',
        ],
      },
      boxShadow: {
        card: '0 1px 2px rgba(87, 64, 37, 0.05), 0 4px 16px rgba(87, 64, 37, 0.06)',
        'card-hover': '0 2px 4px rgba(87, 64, 37, 0.07), 0 10px 28px rgba(87, 64, 37, 0.10)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(12px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        pop: {
          '0%': { opacity: '0', transform: 'scale(0.94)' },
          '100%': { opacity: '1', transform: 'scale(1)' },
        },
        caret: {
          '0%, 45%': { opacity: '1' },
          '50%, 100%': { opacity: '0' },
        },
        wave: {
          '0%, 100%': { transform: 'scaleY(0.35)' },
          '50%': { transform: 'scaleY(1)' },
        },
      },
      animation: {
        'fade-up': 'fade-up 0.45s ease-out both',
        'fade-in': 'fade-in 0.35s ease-out both',
        pop: 'pop 0.3s ease-out both',
        caret: 'caret 1s step-end infinite',
        wave: 'wave 1s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
