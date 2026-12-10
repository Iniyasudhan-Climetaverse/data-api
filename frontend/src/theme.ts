// "Rose Plum" theme (picked from the design canvas, idea 08) on the "Ocean Breeze" layout (idea 06).
// Every colour the app uses is in COLORS, so a new theme only means changing this file.

import { createTheme, type MantineColorsTuple } from '@mantine/core';

export const COLORS = {
  bg: '#FBF6F8',          // page background
  surface: '#FFFFFF',     // cards
  surface2: '#F6E6ED',    // soft fills: icon squares, current step, hover
  text: '#2B1420',        // main text
  muted: '#6E5161',       // secondary text (passes 4.5:1 on white and on bg)
  border: '#EED9E2',      // card and table borders
  primary: '#9D174D',     // buttons, links, done steps
  rail: '#2B1420',        // the dark icon rail on the left
  accent: '#C2410C',      // warnings, "out of date"
  success: '#047857',     // "done"
  codeBg: '#2B1420',      // code viewer background
  codeText: '#FCE4EF',    // code viewer text
};

// Mantine needs 10 shades per colour (light -> dark). Shade 7 is the plum used for buttons.
const plum: MantineColorsTuple = [
  '#fdf2f7', '#fbe4ee', '#f6c6da', '#efa0c0', '#e472a1',
  '#d14a83', '#b72a68', '#9d174d', '#7f1240', '#5e0d30',
];

export const theme = createTheme({
  primaryColor: 'plum',
  primaryShade: 7,
  colors: { plum },
  fontFamily: 'Sora, Segoe UI, sans-serif',
  fontFamilyMonospace: 'JetBrains Mono, Consolas, monospace',
  headings: { fontFamily: 'Sora, Segoe UI, sans-serif', fontWeight: '800' },
  defaultRadius: 'md',
  radius: { sm: '8px', md: '12px', lg: '16px', xl: '20px' },
  components: {
    Card: { defaultProps: { radius: 'lg', withBorder: true, padding: 'lg' } },
    Button: { defaultProps: { radius: 'md' } },
    Badge: { defaultProps: { radius: 'xl' } },
  },
});

// Same meaning as in the Excel files: error red, needs a decision yellow, info grey.
export const STATUS_COLOR = {
  ready: 'plum',
  done: 'teal',
  stale: 'orange',
  not_started: 'gray',
} as const;

// Soft card shadow used on every card.
export const CARD_SHADOW = '0 1px 2px rgba(43, 20, 32, 0.04), 0 8px 24px rgba(43, 20, 32, 0.05)';
