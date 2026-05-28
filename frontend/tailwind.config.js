/** @type {import('tailwindcss').Config}
 *  线条描边风格:灰阶层级 + 1-2px 线框 + 极少实色填充
 *  状态色仅在小 dot 使用,避免大面积色块
 */
export default {
  content: ['./index.html', './src/**/*.{vue,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // 灰阶 ink 层级(从深到浅,8 阶)
        ink: {
          DEFAULT: '#0a0a0a',
          2: '#262626',
          3: '#525252',
          4: '#737373',
          5: '#a3a3a3',
          6: '#d4d4d4',
        },
        // 线条(边框)层级
        line: {
          DEFAULT: '#e5e5e5',
          2: '#f5f5f5',
          strong: '#a3a3a3',
        },
        // 背景层级(都偏中性,不带紫)
        surface: {
          DEFAULT: '#ffffff',
          2: '#fafafa',
          3: '#f5f5f5',
        },
        // 状态点专用(不做实色填充按钮)
        success: '#16a34a',
        warning: '#ca8a04',
        danger: '#dc2626',
        info: '#2563eb',
      },
      fontFamily: {
        sans: ['Inter', 'PingFang SC', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
      letterSpacing: {
        DEFAULT: '0.005em',
        wide: '0.02em',
        wider: '0.05em',
        widest: '0.1em',
      },
      borderRadius: {
        DEFAULT: '2px',
        sm: '2px',
        md: '4px',
        lg: '6px',
        xl: '8px',
        full: '9999px',
      },
      transitionDuration: {
        DEFAULT: '150ms',
      },
      spacing: {
        'stack-sm': '0.75rem',
        'stack-md': '1.5rem',
        'stack-xl': '3rem',
        gutter: '1.5rem',
        'inset-card': '1.5rem',
        'margin-page': '4rem',
      },
    },
  },
  plugins: [],
}
