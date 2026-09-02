import { defineConfig } from 'vite';

export default defineConfig({
  base: '/static/dist/',
  build: {
    manifest: true,
    outDir: 'static/dist',
    rollupOptions: {
      input: 'src/main.js',
    },
  },
});