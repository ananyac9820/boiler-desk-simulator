import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The Python model in ../backend/app is bundled into the web app and run in the
// browser with Pyodide, so the dev server must be allowed to read it.
export default defineConfig({
  plugins: [react()],
  server: { fs: { allow: ['..'] } },
});
