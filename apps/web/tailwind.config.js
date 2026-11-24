/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Brand — from DESIGN.md §2
        'brand-primary': '#16675B',
        'brand-hover': '#125548',
        'brand-soft': '#EAF3F0',
        // Text
        'text-primary': '#1B2B34',
        'text-secondary': '#4D5D64',
        'text-muted': '#67767C',
        // Surfaces
        'surface-page': '#F7F8F7',
        'surface-card': '#FFFFFF',
        'surface-subtle': '#F0F3F2',
        // Borders
        'border-default': '#D9E1DF',
        // Semantic
        'link': '#125A91',
        'focus': '#1467A7',
        'success': '#19663C',
        'warning': '#815500',
        'danger': '#AA2C31',
        'info': '#145A87',
        // Chart series (from DESIGN.md §4)
        'chart-teal': '#16675B',
        'chart-blue': '#315F86',
        'chart-bronze': '#8B6A35',
        'chart-purple': '#72618D',
        'chart-gray': '#79878B',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      fontSize: {
        'display': ['36px', { lineHeight: '44px' }],
        'h1': ['28px', { lineHeight: '36px' }],
        'h2': ['24px', { lineHeight: '32px' }],
        'h3': ['20px', { lineHeight: '28px' }],
        'h4': ['16px', { lineHeight: '24px' }],
        'body': ['15px', { lineHeight: '24px' }],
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
