import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'

// `npm run dev` runs outside Splunk. dev/mock-gateway.mjs answers in its place.
const MOCK = 'http://127.0.0.1:18443'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: { '/en-US': MOCK, '/static/app': MOCK },
  },
  base: process.env.NODE_ENV === 'development' ? '/' : '/static/app/Splunk_Ninja/',
  build: {
    outDir: '../appserver/static',
    emptyOutDir: false,
    rollupOptions: {
      output: {
        // Splunk loads bundle.js with a plain <script> tag (not type=module),
        // so we MUST emit a single self-contained file. inlineDynamicImports
        // collapses dynamic chunks; the first manualChunks: undefined cancels
        // any vendor-splitting heuristic Rolldown may apply.
        inlineDynamicImports: true,
        manualChunks: undefined,
        // Splunk dashboard script= and stylesheet= paths are relative to appserver/static/
        entryFileNames: 'js/bundle.js',
        chunkFileNames: 'js/[name]-[hash].js',
        assetFileNames: (assetInfo) => {
          const name = assetInfo.names?.[0] ?? assetInfo.name ?? ''
          if (name === 'index.css') return 'css/bundle.css'
          // Keep fonts/images in their own directory
          if (/\.(woff2?|ttf|eot|otf)$/.test(name)) return 'css/[name][extname]'
          return 'css/[name][extname]'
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
