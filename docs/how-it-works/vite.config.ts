import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Relative base, so the build works from any folder: a subpath on autometa.tech, GitHub Pages, or a static host.
export default defineConfig({ base: './', plugins: [react(), tailwindcss()] })
