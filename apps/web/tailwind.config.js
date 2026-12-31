/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Brand — TrustSetu civic palette (#064E1B, #FF9933, #FFFFFF, #000080)
        'brand-primary': 'rgb(var(--rgb-brand-primary) / <alpha-value>)',
        'brand-hover': 'rgb(var(--rgb-brand-hover) / <alpha-value>)',
        'brand-soft': 'rgb(var(--rgb-brand-soft) / <alpha-value>)',
        'brand-secondary': 'rgb(var(--rgb-brand-secondary) / <alpha-value>)',
        'brand-accent': 'rgb(var(--rgb-brand-accent) / <alpha-value>)',
        // Text
        'text-primary': 'rgb(var(--rgb-text-primary) / <alpha-value>)',
        'text-secondary': 'rgb(var(--rgb-text-secondary) / <alpha-value>)',
        'text-muted': 'rgb(var(--rgb-text-muted) / <alpha-value>)',
        // Surfaces
        'surface-page': 'rgb(var(--rgb-surface-page) / <alpha-value>)',
        'surface-card': 'rgb(var(--rgb-surface-card) / <alpha-value>)',
        'surface-subtle': 'rgb(var(--rgb-surface-subtle) / <alpha-value>)',
        // Borders
        'border-default': 'rgb(var(--rgb-border-default) / <alpha-value>)',
        // Semantic
        'link': 'rgb(var(--rgb-link) / <alpha-value>)',
        'focus': 'rgb(var(--rgb-focus) / <alpha-value>)',
        'success': 'rgb(var(--rgb-success) / <alpha-value>)',
        'warning': 'rgb(var(--rgb-warning) / <alpha-value>)',
        'danger': 'rgb(var(--rgb-danger) / <alpha-value>)',
        'info': 'rgb(var(--rgb-info) / <alpha-value>)',
        'status-success': 'rgb(var(--rgb-success) / <alpha-value>)',
        'status-danger': 'rgb(var(--rgb-danger) / <alpha-value>)',
        'status-info': 'rgb(var(--rgb-info) / <alpha-value>)',
        'status-warning': 'rgb(var(--rgb-warning) / <alpha-value>)',
        // Chart series (from DESIGN.md §4)
        'chart-teal': '#16675B',
        'chart-blue': '#315F86',
        'chart-bronze': '#8B6A35',
        'chart-purple': '#72618D',
        'chart-gray': '#79878B',
      },
      fontFamily: {
        sans: ['Inter', 'Poppins', 'system-ui', '-apple-system', 'sans-serif'],
        brand: ['Poppins', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      fontSize: {
        'display': ['36px', { lineHeight: '44px' }],
        'h1': ['28px', { lineHeight: '36px' }],
        'h2': ['24px', { lineHeight: '32px' }],
        'h3': ['20px', { lineHeight: '28px' }],
        'h4': ['16px', { lineHeight: '24px' }],
        'body': ['16px', { lineHeight: '24px' }],
      },
      spacing: {
        // 4px base spacing system from DESIGN.md
        '0.5': '2px',
        '1': '4px',
        '2': '8px',
        '3': '12px',
        '4': '16px',
        '5': '20px',
        '6': '24px',
        '8': '32px',
        '10': '40px',
        '12': '48px',
        '16': '64px',
      },
      borderRadius: {
        'sm': '4px',
        'md': '6px',
        'lg': '8px',
        'xl': '12px',
      },
      maxWidth: {
        'content': '1440px',
      },
      gridTemplateColumns: {
        'desktop': 'repeat(12, minmax(0, 1fr))',
        'tablet': 'repeat(8, minmax(0, 1fr))',
        'mobile': 'repeat(4, minmax(0, 1fr))',
      },
    },
  },
  plugins: [
    require('@tailwindcss/forms'),
  ],
}
