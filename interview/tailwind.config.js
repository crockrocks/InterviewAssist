// Colours are CSS variables (src/index.css), so light and dark share the same class names.
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: { sans: ['"Inter Variable"', 'system-ui', 'sans-serif'] },
      colors: Object.fromEntries(
        ['bg', 'panel', 'sunken', 'line', 'ink', 'muted', 'accent', 'on-accent', 'warn', 'bad'].map((n) => [n, token(n)]),
      ),
      boxShadow: { pop: '0 12px 32px -8px rgb(0 0 0 / 0.25), 0 2px 6px rgb(0 0 0 / 0.08)' },
    },
  },
};
