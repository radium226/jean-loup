import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The one of `mise //app:start`
const SERVER = 'http://127.0.0.1:8080'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    // Where the Python package looks for it
    outDir: '../server/src/radium226/jean_loup/app/website/static',
    emptyOutDir: true,
  },
  server: {
    proxy: { '/api': SERVER, '/pictures/': SERVER, '/thumbnails/': SERVER, '/videos/': SERVER },
  },
})
