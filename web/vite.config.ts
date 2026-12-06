import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: process.env.GITHUB_ACTIONS ? '/PTIT_LSD/' : '/',
  plugins: [react()],
  server: {
    host: 'localhost',
    port: 5173,
    open: false,
  },
});
