/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: 'var(--bg-canvas)',
        surface: 'var(--bg-surface)',
        elevated: 'var(--bg-elevated)',
        line: 'var(--border-line)',
        ink: 'var(--text-primary)',
        muted: 'var(--text-muted)',
        subtle: 'var(--text-subtle)',
        vip: 'var(--accent-vip)',
        pulse: 'var(--accent-pulse)',
      },
      fontFamily: {
        serif: [
          '"Playfair Display"',
          '"Noto Serif TC"',
          'Georgia',
          '"Songti TC"',
          'serif',
        ],
        sans: [
          '"Inter"',
          '"Noto Sans TC"',
          '"PingFang TC"',
          'system-ui',
          '-apple-system',
          'sans-serif',
        ],
      },
    },
  },
  plugins: [],
};
