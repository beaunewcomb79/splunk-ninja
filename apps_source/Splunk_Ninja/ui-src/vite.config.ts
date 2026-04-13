import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: process.env.NODE_ENV === 'development' ? '/' : '/static/app/Splunk_Ninja/ui/',
  build: {
    outDir: '../appserver/static/ui',
    emptyOutDir: true,
    rollupOptions: {
      output: {
        entryFileNames: 'assets/main.js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: (assetInfo) => {
          // Rename the CSS entry to main.css for stable Mako template reference
          const name = assetInfo.names?.[0] ?? assetInfo.name ?? ''
          if (name === 'index.css') return 'assets/main.css'
          return 'assets/[name][extname]'
        },
      },
    },
  },
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
})
