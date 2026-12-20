/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        'cs-bg': 'var(--cs-bg)',
        'cs-bg-secondary': 'var(--cs-bg-secondary)',
        'cs-card': 'var(--cs-card)',
        'cs-card-hover': 'var(--cs-card-hover)',
        'cs-border': 'var(--cs-border)',
        'cs-accent': '#3B82F6',
        'cs-cyan': 'rgb(var(--cs-cyan-rgb) / <alpha-value>)',
        'cs-success': '#22C55E',
        'cs-warning': '#F59E0B',
        'cs-danger': '#EF4444',
        'cs-text': 'var(--cs-text)',
        'cs-muted': 'var(--cs-muted)',
      },
      fontFamily: {
        sans: [
          'Inter',
          'Noto Sans Kannada',
          'Noto Sans Devanagari',
          'system-ui',
          '-apple-system',
          'sans-serif',
        ],
        heading: [
          'Plus Jakarta Sans',
          'Inter',
          'Noto Sans Kannada',
          'Noto Sans Devanagari',
          'system-ui',
          'sans-serif',
        ],
      },
      boxShadow: {
        card: '0 8px 28px -14px rgba(2, 8, 23, 0.45)',
        'card-light': '0 6px 24px -12px rgba(15, 23, 42, 0.12)',
        soft: '0 4px 16px -4px rgba(15, 27, 45, 0.25)',
        glow: '0 0 48px -16px rgba(6, 182, 212, 0.35)',
      },
    },
  },
  plugins: [],
};
