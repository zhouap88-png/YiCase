/** @type {import('tailwindcss').Config}
 *  设计 token 抄自 docs/design/visual_outline/DESIGN.md(Material Design 3 风格)
 *  双色强调:primary-container(蓝 #2563eb)+ secondary-container(橙 #fd651e)
 */
export default {
  content: [
    './index.html',
    './src/**/*.{vue,ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        // Surface 层
        background: '#faf8ff',
        surface: '#faf8ff',
        'surface-dim': '#d9d9e5',
        'surface-bright': '#faf8ff',
        'surface-container-lowest': '#ffffff',
        'surface-container-low': '#f3f3fe',
        'surface-container': '#ededf9',
        'surface-container-high': '#e7e7f3',
        'surface-container-highest': '#e1e2ed',
        'surface-variant': '#e1e2ed',
        'surface-tint': '#0053db',
        'on-surface': '#191b23',
        'on-surface-variant': '#434655',
        'on-background': '#191b23',
        'inverse-surface': '#2e3039',
        'inverse-on-surface': '#f0f0fb',
        outline: '#737686',
        'outline-variant': '#c3c6d7',
        'border-subtle': '#e5e7eb',
        'bg-off-white': '#fafafa',

        // Primary(蓝)
        primary: '#004ac6',
        'on-primary': '#ffffff',
        'primary-container': '#2563eb',
        'on-primary-container': '#eeefff',
        'primary-fixed': '#dbe1ff',
        'primary-fixed-dim': '#b4c5ff',
        'on-primary-fixed': '#00174b',
        'on-primary-fixed-variant': '#003ea8',
        'inverse-primary': '#b4c5ff',

        // Secondary(橙)
        secondary: '#a73a00',
        'on-secondary': '#ffffff',
        'secondary-container': '#fd651e',
        'on-secondary-container': '#571a00',
        'secondary-fixed': '#ffdbce',
        'secondary-fixed-dim': '#ffb599',
        'on-secondary-fixed': '#370e00',
        'on-secondary-fixed-variant': '#7f2b00',

        // Tertiary(备用)
        tertiary: '#943700',
        'on-tertiary': '#ffffff',
        'tertiary-container': '#bc4800',
        'on-tertiary-container': '#ffede6',
        'tertiary-fixed': '#ffdbcd',
        'tertiary-fixed-dim': '#ffb596',
        'on-tertiary-fixed': '#360f00',
        'on-tertiary-fixed-variant': '#7d2d00',

        // Error / Success
        error: '#ba1a1a',
        'on-error': '#ffffff',
        'error-container': '#ffdad6',
        'on-error-container': '#93000a',
        success: '#16a34a',

        // 别名
        ink: '#0f172a',
        'gray-neutral': '#94a3b8',
      },
      borderRadius: {
        DEFAULT: '0.25rem',
        lg: '0.5rem',
        xl: '0.75rem',
        full: '9999px',
      },
      spacing: {
        'stack-sm': '0.75rem',
        'stack-md': '1.5rem',
        'stack-xl': '3rem',
        gutter: '1.5rem',
        'inset-card': '2rem',
        'margin-page': '4rem',
      },
      fontFamily: {
        sans: ['Inter', 'PingFang SC', 'system-ui', 'sans-serif'],
        display: ['Outfit', 'Inter', 'PingFang SC', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
