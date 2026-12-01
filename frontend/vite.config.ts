import { copyFileSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { defineConfig, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'

// shown on the website (footer, hero); bump it in package.json when releasing
const { version } = JSON.parse(readFileSync(resolve('package.json'), 'utf8')) as { version: string }

// `npm run build:site` builds the public website (landing, demo, docs; no backend) into
// dist-site/, e.g. for GitHub Pages with SITE_BASE=/<repo>/. `npm run build:preview` builds
// the same website without the install guide and the links to the repository (landing and
// demo only), for a host that publishes from a private repository (Cloudflare, wrangler.jsonc).
export default defineConfig(({ mode }) => {
  const site = mode === 'site' || mode === 'preview'
  const spaFallback: Plugin = {
    name: 'spa-404',
    apply: 'build',
    closeBundle() {
      // GitHub Pages serves 404.html for unknown paths: let the router handle them.
      // Cloudflare is told to do it in wrangler.jsonc (and Cloudflare Pages does it by itself,
      // as long as there is no 404.html).
      if (mode === 'site') copyFileSync(resolve('dist-site/index.html'), resolve('dist-site/404.html'))
    },
  }
  return {
    base: site ? (process.env.SITE_BASE ?? '/') : '/',
    define: { __APP_VERSION__: JSON.stringify(version) },
    plugins: [vue(), spaFallback],
    // three.js (3D replay) is a lazy chunk of ~600 kB, loaded only when the replay opens
    build: { outDir: site ? 'dist-site' : 'dist', chunkSizeWarningLimit: 800 },
    server: {
      port: 5173,
      proxy: {
        '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      },
    },
  }
})
