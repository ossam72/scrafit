/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './templates/**/*.html',
    './apps/**/templates/**/*.html',
    './src/**/*.js',
  ],
  theme: {
    extend: {
      colors: {
        'pr-global':  '#1a6b3a',
        'pr-meebo':   '#c0622a',
        'pr-laafi':   '#0c8a6b',
        'pr-service': '#2d5ad6',
        'pr-riibo':   '#d9306c',
        'pr-travel':  '#1782bd',
      },
    },
  },
  plugins: [],
};