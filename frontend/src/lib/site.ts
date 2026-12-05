/** Public website build (GitHub Pages): no backend, the analysis app is replaced by an install guide. */
export const SITE = import.meta.env.VITE_SITE === '1'
/**
 * Preview website (`npm run build:preview`): the landing page and the demo only, online
 * before the code is published. No link to the repository, no install guide; visitors are
 * asked for their feedback instead.
 */
export const PREVIEW = import.meta.env.VITE_PREVIEW === '1'
/** where preview visitors send their feedback (a form, a mailto: link), given at build time */
export const FEEDBACK_URL: string = import.meta.env.VITE_FEEDBACK_URL ?? ''
export const REPO_URL = 'https://github.com/nitocode/nitomatch'
/** "0.1.0-beta" (package.json) */
export const VERSION = __APP_VERSION__
/** a beta version: the website and the app say "NitoMatch Beta" rather than a number */
export const BETA = /-beta\b/.test(VERSION)
/** for display: "Beta", or "v1.0" (the patch number only matters in the changelog) */
export const VERSION_LABEL = BETA ? 'Beta' : `v${VERSION.split('-')[0].split('.').slice(0, 2).join('.')}`
