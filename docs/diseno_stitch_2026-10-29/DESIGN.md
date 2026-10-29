---
name: Clinical Precision Audit Interface
colors:
  surface: '#faf8ff'
  surface-dim: '#d2d9f4'
  surface-bright: '#faf8ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f3ff'
  surface-container: '#eaedff'
  surface-container-high: '#e2e7ff'
  surface-container-highest: '#dae2fd'
  on-surface: '#131b2e'
  on-surface-variant: '#444651'
  inverse-surface: '#283044'
  inverse-on-surface: '#eef0ff'
  outline: '#757682'
  outline-variant: '#c5c5d3'
  surface-tint: '#4059aa'
  primary: '#00236f'
  on-primary: '#ffffff'
  primary-container: '#1e3a8a'
  on-primary-container: '#90a8ff'
  inverse-primary: '#b6c4ff'
  secondary: '#006d30'
  on-secondary: '#ffffff'
  secondary-container: '#92f5a4'
  on-secondary-container: '#007233'
  tertiary: '#4a1d00'
  on-tertiary: '#ffffff'
  tertiary-container: '#6c2e00'
  on-tertiary-container: '#ff8e49'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dce1ff'
  primary-fixed-dim: '#b6c4ff'
  on-primary-fixed: '#00164e'
  on-primary-fixed-variant: '#264191'
  secondary-fixed: '#95f8a7'
  secondary-fixed-dim: '#79db8d'
  on-secondary-fixed: '#00210a'
  on-secondary-fixed-variant: '#005323'
  tertiary-fixed: '#ffdbca'
  tertiary-fixed-dim: '#ffb68e'
  on-tertiary-fixed: '#331200'
  on-tertiary-fixed-variant: '#763300'
  background: '#faf8ff'
  on-background: '#131b2e'
  surface-variant: '#dae2fd'
typography:
  headline-xl:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.015em
  headline-sm:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
    letterSpacing: -0.01em
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
    letterSpacing: -0.005em
  body-sm:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
    letterSpacing: 0em
  mono-currency:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
    letterSpacing: -0.01em
  mono-code:
    fontFamily: JetBrains Mono
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.04em
  label-xs:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 14px
    letterSpacing: 0.03em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-dense: 0.5rem
  margin: 1.5rem
  margin-compact: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 0.75rem
  space-lg: 1rem
  space-xl: 1.5rem
---

## Brand & Style

The design system establishes a high-performance, clinical-grade digital environment engineered for concurrent medical-billing audits, regulatory compliance, and fiscal triage. Designed for auditors, billing directors, and forensic accountants operating within high-volume hospital ecosystems, the visual language balances extreme data density with cognitive serenity. 

Inspired by the precision and craftsmanship of tools like Linear, Stripe Dashboard, and Vercel, this system replaces bloated legacy healthcare UI with a disciplined, low-chroma workspace. Every pixel serves traceability, legal certainty, and rapid keyboard-first navigation. 

### Design Principles
- **Uncompromising Legibility:** Medical codification (ICD-10, CUPS, Resolución 2284 de 2023) and multi-million COP balances take absolute priority over decorative visuals.
- **Architectural Subtlety:** Structure is created through micro-borders, semantic surface hierarchy, and precise typography rather than heavy shadows or saturated fills.
- **Auditable Predictability:** Color is never ornamental; every tint directly signifies an audit state, legal timeline threshold, or operational risk.

## Colors

The palette leverages an institutional dark blue anchor paired with clinical semantic signals and a balanced slate neutral scale. Contrast compliance meets WCAG AAA standards for all text representations and dense analytical tables.

### Primary Spectrum (Institutional Audit)
- `slate-950` (`#0F172A`): Primary deep canvas text, active high-emphasis borders, dark-mode root background.
- `navy-900` (`#1E3A8A`): Institutional core; primary interactive states, audit timeline anchors.
- `blue-600` (`#1D4ED8`): Active focus rings, selected table rows, contextual operational links.
- `blue-50` (`#EFF6FF`): Primary interactive soft hover and data selection tier.

### Semantic Triage (Resolución 2284 & Glosa Workflow)
- **Clinical Success / Radicado:**
  - Solid: `#15803D` (Foreground text and solid badges)
  - Surface: `#DCFCE7` (Badge background)
  - Border: `#86EFAC` (Subtle container border)
- **Preventive Alert / Subsanable Requerido:**
  - Solid: `#B45309` (Notice text, warning borders)
  - Surface: `#FEF3C7` (Warning background fill)
  - Border: `#FDE68A` (Warning perimeter)
- **Irrecoverable / Glosa Ratificada / Vencida:**
  - Solid: `#B91C1C` (Critical discrepancy text)
  - Surface: `#FEE2E2` (Critical alert fill)
  - Border: `#FCA5A5` (Critical boundary highlight)

### Neutrals (Slate Canvas)
- `canvas-bg`: `#F8FAFC` (Light default workspace) | `#0B0F19` (Dark mode core)
- `surface-elevated`: `#FFFFFF` (Card/Data-table cell) | `#111827` (Dark mode surface)
- `border-subtle`: `#E2E8F0` (Light mode 1px dividers) | `#1E293B` (Dark mode 1px dividers)
- `text-muted`: `#64748B` (Metadata, unit labels, table headers)

## Typography

The typographic hierarchy is built on functional utility and visual structure. `Inter` drives contextual headings and narrative records, utilizing variable optical weight for compact rendering. `JetBrains Mono` handles data-rich strings, legal codes, and monetary figures.

### Typographic Rules
- **Tabular Figures:** All numeric rendering in `Inter` must enforce `font-feature-settings: "tnum" 1, "cv05" 1` to guarantee vertical decimal alignment across multi-line financial summaries.
- **Monetary Formatting:** Colombian peso values must strictly render with right alignment in `mono-currency` using the format `$ 1.234.567` (space separator after currency token, period separators for thousands).
- **Normative Codes:** Codes mapped to Resolución 2284 de 2023 (e.g., `TA0201`, `SO0101`, `AU0101`) use uppercase `mono-code` inside micro-pill containers.

## Layout & Spacing

The layout is constructed on an absolute 8px grid baseline with 4px sub-divisions for high-density tabular and inspection splits.

### Workspace Shell
- **Structure:** 3-pane responsive layout: fixed-collapsible primary navigation (240px -> 64px), active audit queue ledger (360px), and fluid inspection/evidence canvas (calc(100% - 600px)).
- **Breakpoints:**
  - `Desktop Wide (>= 1440px)`: Full three-pane side-by-side inspection view with live XML/RIPS validation drawer.
  - `Desktop Compact (1024px - 1439px)`: Ledger auto-collapses to modal side-sheet; audit canvas occupies remaining viewport.
  - `Mobile / Tablet (< 1024px)`: Single-column linear view prioritizing audit status validation and triage lists.
- **Internal Density:** Table row heights are locked at 36px (`compact`) and 44px (`default`). Padding inside data cells is restricted to `space-sm` vertically and `space-md` horizontally.

## Elevation & Depth

This system avoids heavy shadows and skeuomorphic blur layers, maintaining a sharp visual surface reminiscent of developer-grade toolsets.

### Surface and Depth Rules
- **Flat Architectural Tiering:** Hierarchy is driven by surface contrast. Background is `slate-50` (`#F8FAFC`); operational cards, data grids, and modals sit on `#FFFFFF`, bounded by a hairline `1px solid #E2E8F0` border.
- **Subtle Ambient Shadows:**
  - Resting Cards & Panels: No shadow (`box-shadow: none`), purely demarcated by `1px` borders.
  - Contextual Popovers & Datepickers: `box-shadow: 0 4px 6px -1px rgba(15, 23, 42, 0.05), 0 2px 4px -2px rgba(15, 23, 42, 0.05);`
  - Floating Action Modals / Audit Dispute Drawers: `box-shadow: 0 20px 25px -5px rgba(15, 23, 42, 0.08), 0 8px 10px -6px rgba(15, 23, 42, 0.04);`
- **Active Focus & Row Selections:** Focus rings use an interior hairline border combined with an exterior offset: `box-shadow: 0 0 0 2px #FFFFFF, 0 0 0 4px #1D4ED8`.

## Shapes

The geometric framework balances technical precision with modern enterprise refinement. An explicit base radius of `10px` (`0.625rem`) is implemented across container components, while inner elements scale downwards proportionally to prevent corner distortion.

### Shape Tokens
- **Root Cards, Containers, and Data Panels:** `10px` (`rounded-lg`)
- **Interactive Inputs, Dropdowns, and Buttons:** `6px` (`rounded-md`)
- **Status Badges, Legal Code Tokens, and Tags:** `4px` (`rounded-sm`)
- **Audit Metric Avatars and Action Indicators:** Full circular (`rounded-full`)

## Components

### Status Badges (Resolución 2284 de 2023)
Badges feature an uppercase micro-typography layout (`label-xs`), 1px structural borders, and standardized semantic configurations:
- **`LISTO PARA RADICAR`**: Surface `#DCFCE7`, Border `#86EFAC`, Text `#15803D`. Prefix with checkmark icon.
- **`NO LISTO - [Motivo]`**: Surface `#FEE2E2`, Border `#FCA5A5`, Text `#B91C1C`. Displays truncated legal cause (e.g., `NO LISTO - SIN SOPORTE`).
- **`ANTES DE RADICAR, COMPLETE`**: Surface `#FEF3C7`, Border `#FDE68A`, Text `#B45309`. Indicates pending field validations.
- **`EN CONCILIACIÓN`**: Surface `#EFF6FF`, Border `#BFDBFE`, Text `#1D4ED8`. Indicates open bilateral debate.
- **`RADICADA`**: Surface `#F1F5F9`, Border `#CBD5E1`, Text `#475569`. Locked archive state.

### Code Pills (Normative Indicators)
- Monospaced badges for codes like `TA0201`, `SO0101`, `AU0101`, `CO0101`, `CL0101`, `FA0201`.
- Built with `#F1F5F9` background, `#CBD5E1` border, `#334155` text, and a letter-spacing of `0.04em`. Hover triggers a tooltip explaining the exact glosa classification under Colombian health authority rules.

### Action Buttons
- **Primary:** `#1E3A8A` background, `#FFFFFF` text, `1px solid #172554` outline. Subtle transition to `#1D4ED8` on hover.
- **Secondary / Subdued:** Transparent background, `1px solid #E2E8F0` border, `#0F172A` text. `#F8FAFC` fill on hover.
- **Destructive (Glosa Insanable):** Transparent fill, `1px solid #FCA5A5` border, `#B91C1C` text. `#FEE2E2` fill on hover.
- Height is locked to 32px for table-row inline buttons and 38px for primary global actions.

### Data Tables & Financial Ledgers
- Borders: `1px solid #E2E8F0`. Zebra striping is omitted; hover states use `#F8FAFC`.
- Headers: Background `#F8FAFC`, typography `label-xs` in `#64748B`, uppercase, border-bottom `1px solid #CBD5E1`.
- Number columns (Valor Facturado, Valor Glosado, Valor Aceptado): Right-aligned, using `mono-currency` with tabular numerals.
- Date columns: Rendered as `dd-mm-aaaa` (e.g., `14-03-2025`) using tabular figures to maintain horizontal uniformity across records.

### Audit Inspection Cards
- White background (`#FFFFFF`) with 10px corner radius and a 1px border (`#E2E8F0`).
- Header areas feature a left-hand 3px vertical accent bar corresponding to the triage color (Green, Amber, or Red) to provide instantaneous visual indexing without consuming vertical space.