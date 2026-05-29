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
        // Surface 层(纯白主题:全部 #ffffff / 中性灰,无紫调)
        background: '#ffffff',
        surface: '#ffffff',
        'surface-dim': '#f3f4f6',
        'surface-bright': '#ffffff',
        'surface-container-lowest': '#ffffff',
        'surface-container-low': '#ffffff',
        'surface-container': '#ffffff',
        'surface-container-high': '#f9fafb',
        'surface-container-highest': '#f3f4f6',
        'surface-variant': '#f9fafb',
        'surface-tint': '#0053db',
        'on-surface': '#0f172a',
        'on-surface-variant': '#475569',
        'on-background': '#0f172a',
        'inverse-surface': '#2e3039',
        'inverse-on-surface': '#f9fafb',
        outline: '#64748b',
        'outline-variant': '#e5e7eb',
        'border-subtle': '#e5e7eb',
        'bg-off-white': '#ffffff',

        // Primary(蓝)
        primary: '#004ac6',
        'on-primary': '#ffffff',
        'primary-container': '#2563eb',
        'on-primary-container': '#ffffff',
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
        'headline-xl': ['Outfit', 'Inter', 'sans-serif'],
        'headline-lg': ['Outfit', 'Inter', 'sans-serif'],
        'headline-md': ['Outfit', 'Inter', 'sans-serif'],
        'body-lg': ['Inter', 'sans-serif'],
        'body-md': ['Inter', 'sans-serif'],
        'body-sm': ['Inter', 'sans-serif'],
        'label-caps': ['Inter', 'sans-serif'],
        'label-mono': ['JetBrains Mono', 'monospace'],
      },
      fontSize: {
        // 设计稿 typography scale(docs/design-white-theme)
        'headline-xl': ['40px', { lineHeight: '48px', letterSpacing: '-0.02em', fontWeight: '700' }],
        'headline-lg': ['32px', { lineHeight: '40px', letterSpacing: '-0.01em', fontWeight: '600' }],
        'headline-md': ['24px', { lineHeight: '32px', fontWeight: '600' }],
        'body-lg': ['18px', { lineHeight: '28px', fontWeight: '400' }],
        'body-md': ['16px', { lineHeight: '24px', fontWeight: '400' }],
        'body-sm': ['14px', { lineHeight: '20px', fontWeight: '400' }],
        'label-caps': ['12px', { lineHeight: '16px', letterSpacing: '0.05em', fontWeight: '700' }],
        'label-mono': ['13px', { lineHeight: '16px', letterSpacing: '0.02em', fontWeight: '500' }],
      },
    },
  },
  plugins: [],
}
