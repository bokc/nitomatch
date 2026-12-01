import { createI18n } from 'vue-i18n'
import fr from './fr'
import en from './en'

export type Lang = 'fr' | 'en'
export const LANGS: Lang[] = ['fr', 'en']

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem('nitobad.lang')
    if (saved === 'fr' || saved === 'en') return saved
  } catch {
    /* storage unavailable */
  }
  return navigator.language?.toLowerCase().startsWith('fr') ? 'fr' : 'en'
}

export const i18n = createI18n({
  legacy: false,
  locale: initialLang(),
  fallbackLocale: 'en',
  messages: { fr, en },
})

export function setLang(lang: Lang) {
  i18n.global.locale.value = lang
  document.documentElement.lang = lang
  try {
    localStorage.setItem('nitobad.lang', lang)
  } catch {
    /* ignore */
  }
}
