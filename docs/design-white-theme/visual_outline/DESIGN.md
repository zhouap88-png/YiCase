---
name: Visual Outline
colors:
  surface: '#faf8ff'
  surface-dim: '#d9d9e5'
  surface-bright: '#faf8ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f3fe'
  surface-container: '#ededf9'
  surface-container-high: '#e7e7f3'
  surface-container-highest: '#e1e2ed'
  on-surface: '#191b23'
  on-surface-variant: '#434655'
  inverse-surface: '#2e3039'
  inverse-on-surface: '#f0f0fb'
  outline: '#737686'
  outline-variant: '#c3c6d7'
  surface-tint: '#0053db'
  primary: '#004ac6'
  on-primary: '#ffffff'
  primary-container: '#2563eb'
  on-primary-container: '#eeefff'
  inverse-primary: '#b4c5ff'
  secondary: '#a73a00'
  on-secondary: '#ffffff'
  secondary-container: '#fd651e'
  on-secondary-container: '#571a00'
  tertiary: '#943700'
  on-tertiary: '#ffffff'
  tertiary-container: '#bc4800'
  on-tertiary-container: '#ffede6'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dbe1ff'
  primary-fixed-dim: '#b4c5ff'
  on-primary-fixed: '#00174b'
  on-primary-fixed-variant: '#003ea8'
  secondary-fixed: '#ffdbce'
  secondary-fixed-dim: '#ffb599'
  on-secondary-fixed: '#370e00'
  on-secondary-fixed-variant: '#7f2b00'
  tertiary-fixed: '#ffdbcd'
  tertiary-fixed-dim: '#ffb596'
  on-tertiary-fixed: '#360f00'
  on-tertiary-fixed-variant: '#7d2d00'
  background: '#faf8ff'
  on-background: '#191b23'
  surface-variant: '#e1e2ed'
  ink: '#0f172a'
  success: '#16a34a'
  gray-neutral: '#94a3b8'
  border-subtle: '#e5e7eb'
  bg-off-white: '#FAFAFA'
typography:
  headline-xl:
    fontFamily: Inter
    fontSize: 40px
    fontWeight: '700'
    lineHeight: 48px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-mono:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.02em
  label-caps:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '700'
    lineHeight: 16px
    letterSpacing: 0.05em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  margin-page: 4rem
  gutter: 1.5rem
  stack-xl: 3rem
  stack-md: 1.5rem
  stack-sm: 0.75rem
  inset-card: 2rem
---

## Brand & Style

The design system is engineered for **TestFlow**, a sophisticated AI tool specializing in SOW analysis and automated test case generation. The brand personality is grounded in **technical precision, transparency, and airy clarity**. It avoids the heavy "black box" aesthetic of many AI tools in favor of a "Visual Outline" style that emphasizes the logic and structure of the data it processes.

The design style merges **Minimalism** with a high-degree of **Technical Utility**. It relies on high-quality typography and extreme whitespace to reduce cognitive load during complex document analysis. UI elements are defined by thin, precise borders rather than heavy fills or shadows, creating a layout that feels like a well-organized blueprint.

**Core Principles:**
- **Clarity over Decoration:** Every line serves a structural purpose.
- **Extreme Breathability:** Large margins and generous padding prevent information density from feeling overwhelming.
- **Functional Accents:** Vibrant colors are reserved strictly for calls to action and critical status changes.

## Colors

The color strategy for the design system is built on a foundation of "Ink and Paper." The primary canvas uses **White (#FFFFFF)** and **Off-white (#FAFAFA)** to establish a clean, editorial feel. 

- **Primary Blue (#2563eb):** Used for primary actions, selection states, and AI-driven insights.
- **Secondary Orange (#ea580c):** Reserved for test case highlights, warnings, or high-priority generation results.
- **Ink (#0f172a):** The core color for all primary text and structural borders, ensuring maximum legibility.
- **Success Green (#16a34a):** Utilized exclusively for passing test statuses and completion indicators.
- **Border Subtle (#e5e7eb):** The 1px "Visual Outline" color that defines the architecture of the interface without adding visual weight.

The background should feature a subtle **16px dot grid pattern** in `#e5e7eb` at 30% opacity to provide a technical, "drafting table" texture.

## Typography

Typography in the design system is split between two roles: **Narrative/Interaction** (Inter) and **Technical/Data** (JetBrains Mono).

- **Inter** is used for all interface controls, headings, and prose. It is chosen for its exceptional readability and neutral character. Headlines should use a tighter letter-spacing to feel more cohesive.
- **JetBrains Mono** is used for technical identifiers, code snippets, test case IDs (e.g., `TC-001`), and metadata labels. This distinguishes "system data" from "user instructions" at a glance.

**Mobile Scaling:**
On mobile devices, `headline-xl` should scale down to 32px, and `headline-lg` to 24px. Body text remains consistent across devices to ensure legibility.

## Layout & Spacing

This design system utilizes a **Fluid Grid** with intentional "Air Pockets." The layout is defined by a 12-column grid on desktop, but with significantly larger page margins (64px) than standard SaaS applications to create a "Visual Outline" center-stage.

- **Vertical Rhythm:** A strict 8px-based spacing system. 
- **The "Borders-as-Spacers" Rule:** Instead of using solid backgrounds to separate sections, use 1px borders with generous padding.
- **Responsive Behavior:** 
  - **Desktop:** 12 columns, 64px margins.
  - **Tablet:** 8 columns, 32px margins.
  - **Mobile:** 4 columns, 16px margins. Content reflows into a single-column stack.

## Elevation & Depth

In line with the "Visual Outline" aesthetic, this design system **shuns traditional shadows**. Depth is conveyed through:

1.  **Low-Contrast Outlines:** All containers use a 1px border (`#e5e7eb`).
2.  **Tonal Layers:** The primary background is `#FFFFFF`, while secondary containers (like a sidebar or document preview) use `#FAFAFA`.
3.  **Active States:** Only on hover should a subtle, ultra-diffused shadow appear (`box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05)`) to signal interactivity without breaking the flat aesthetic.
4.  **Glassmorphism (Special Case):** High-level modals may use a backdrop blur (12px) with a semi-transparent white surface to maintain the airy feel.

## Shapes

The shape language is consistently rounded but refined. 

- **Standard Elements:** Buttons, input fields, and small cards use a **0.5rem (8px)** radius.
- **Large Containers:** Content sections and main analysis boards use **1rem (16px)** or **1.5rem (24px)** for a softer, more modern silhouette.
- **Interactive Indicators:** Buttons often utilize the rounded-lg (16px) style to create a friendly, approachable touchpoint amidst the technical grid.

## Components

### Buttons
Primary buttons use a solid **Blue (#2563eb)** or **Orange (#ea580c)** fill with white text. Secondary buttons are "Ghost" style: a 1px border of `#e5e7eb` with `Ink` text, switching to a light gray background on hover.

### Status Indicators
Instead of heavy pill-shaped badges, use **Semantic Dots**. 
- A 6px circular dot (Success, Orange, or Neutral Gray) placed to the left of a `label-mono` text element.
- This maintains the minimalist outline aesthetic.

### Input Fields
Inputs are defined by a 1px border. On focus, the border transitions to **Blue (#2563eb)** and thickens to 2px. No inner shadows. The placeholder text uses `gray-neutral`.

### Cards & Containers
Cards have no shadows and no background color (transparent). They are defined solely by a 1px `#e5e7eb` border and generous `inset-card` padding.

### Analysis Chips
Used for tags extracted from SOWs. These should be `label-mono` text with a 1px border and a subtle `#FAFAFA` background.

### Geometric Patterns
Used sparingly behind large headers or in empty states. A pattern of 1px dots spaced 16px apart helps define the "Drafting" aesthetic of the tool.