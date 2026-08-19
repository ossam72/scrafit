import { defineConfig } from 'vite';

export default defineConfig({
  base: '/static/',
  build: {
    manifest: true,
    outDir: 'static/dist',
    rollupOptions: {
      input: 'src/main.js',
    },
  },
});