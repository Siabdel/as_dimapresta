import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Suivi de copropriété — SPA unique (pas de multi-vertical ici, contrairement aux
// projets frères sur cette machine) : un seul port dev suffit.
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
  build: {
    // Bakée dans l'app Django, servie en statique — voir copro/apps.py / STATICFILES_DIRS.
    outDir: '../static/copro/dist',
    emptyOutDir: true,
  },
})
