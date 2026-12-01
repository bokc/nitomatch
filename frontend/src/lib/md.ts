/**
 * Tiny inline markdown for the website's text pages (docs, legal notice): **bold**,
 * `code` and [text](url) on HTML-escaped text. Links starting with "/" stay inside the
 * app (router), the others open in a new tab.
 */
import type { Router } from 'vue-router'

const BASE = import.meta.env.BASE_URL.replace(/\/$/, '')
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

export function md(s: string): string {
  return esc(s)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_m, txt: string, url: string) =>
      url.startsWith('/')
        ? `<a href="${BASE}${url}" data-internal="${url}">${txt}</a>`
        : `<a href="${url}" target="_blank" rel="noopener">${txt}</a>`,
    )
}

/** Click handler for a container of md() text: internal links go through the router. */
export function internalLinks(router: Router) {
  return (e: MouseEvent) => {
    const a = (e.target as HTMLElement).closest('a[data-internal]') as HTMLAnchorElement | null
    if (!a || e.ctrlKey || e.metaKey) return
    e.preventDefault()
    router.push(a.dataset.internal!)
  }
}
