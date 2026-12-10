import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// The production bundle calls /api on its own origin (.env.production). In the
// image nginx forwards it; for `npm run preview` this proxy does.
export default defineConfig({
  base: './',
  plugins: [vue()],
  preview: {
    proxy: { '/api': 'http://localhost:8080' },
  },
})
