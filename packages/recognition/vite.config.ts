import { defineConfig } from 'vite';
import { resolve } from 'node:path';

export default defineConfig({
  server: {
    fs: {
      allow: ['../..'],
    },
    watch: {
      ignored: ['**/public/**'],
    },
  },
  optimizeDeps: {
    exclude: ['onnxruntime-web'],
  },
  build: {
    outDir: 'dist-pages',
    rollupOptions: {
      input: {
        main: resolve(__dirname, 'index.html'),
        capture: resolve(__dirname, 'capture.html'),
        spike1: resolve(__dirname, 'spike1.html'),
        spike2: resolve(__dirname, 'spike2.html'),
      },
    },
  },
});
