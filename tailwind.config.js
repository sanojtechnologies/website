/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./index.html', './privacy.html', './404.html'],
  // Use ringColor.DEFAULT (the site's focus token) as is, instead of a blue fallback.
  future: { respectDefaultRingColorOpacity: true },
  theme: {
    extend: {
      colors: {
        ink: 'var(--ink)',
        muted: 'var(--muted)',
        surface: 'var(--surface)',
        accent: {
          DEFAULT: 'var(--accent)',
          hover: 'var(--accent-hover)',
          ink: 'var(--accent-ink)',
        },
        line: 'var(--line)',
        mist: 'var(--bg-mist)',
        edge: 'var(--edge)',
        studio: 'var(--bg)',
        gray: { 400: 'var(--muted)' },
      },
      // Point Tailwind's defaults (preflight borders, placeholders, rings) at the site's own tokens.
      borderColor: { DEFAULT: 'var(--line)' },
      ringColor: { DEFAULT: 'var(--focus)' },
      ringOffsetColor: { DEFAULT: 'var(--bg)' },
      // Tailwind spacing steps that match the Hallmark scale read the tokens.
      spacing: {
        1: 'var(--space-2xs)',
        2: 'var(--space-xs)',
        3: 'var(--space-sm)',
        4: 'var(--space-md)',
        6: 'var(--space-lg)',
        10: 'var(--space-xl)',
        16: 'var(--space-2xl)',
        24: 'var(--space-3xl)',
      },
      fontFamily: {
        display: ['var(--font-display)'],
        sans: ['var(--font-body)'],
      },
    },
  },
  plugins: [],
};
