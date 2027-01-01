import { Link } from 'react-router-dom'
import { Award, Headphones, Mic, ShieldCheck, Sparkles } from 'lucide-react'
import type { TranslationKey } from '../content/translations'
import { Mitra } from '../components/common/Mitra'
import { LanguageSelector } from '../components/common/LanguageSelector'
import { useAppState } from '../hooks/useAppState'
import { useTranslation } from '../hooks/useTranslation'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import { routes } from '../routes/paths'

const highlights: { key: TranslationKey; icon: typeof Headphones; tone: string }[] = [
  { key: 'welcomeHighlightListen', icon: Headphones, tone: 'bg-teal-100 text-teal-700' },
  { key: 'welcomeHighlightChant', icon: Mic, tone: 'bg-lotus-100 text-lotus-700' },
  { key: 'welcomeHighlightBadges', icon: Award, tone: 'bg-saffron-100 text-saffron-700' },
]

export function WelcomePage() {
  const { state } = useAppState()
  const { t } = useTranslation()
  useDocumentTitle(t('tagline'))

  const startTarget = state.profile ? routes.learn : routes.setup

  return (
    <div className="flex flex-col items-center gap-8 py-8 text-center">
      <Mitra size={150} label={t('mitraAlt')} />

      <div className="flex flex-col items-center gap-3">
        <h1 className="text-4xl font-extrabold text-teal-700 sm:text-5xl">
          Sloka Steps
        </h1>
        <p className="text-xl font-semibold text-saffron-600">{t('tagline')}</p>
        <p className="max-w-md text-lg text-ink-700">{t('welcomeIntro')}</p>
      </div>

      <div className="flex w-full max-w-sm flex-col gap-3">
        <Link
          to={startTarget}
          className="inline-flex min-h-13 items-center justify-center gap-2 rounded-2xl bg-teal-600 px-6 py-3 text-lg font-semibold text-white shadow-soft transition-colors hover:bg-teal-700"
        >
          <Sparkles size={22} aria-hidden="true" />
          {t('startLearning')}
        </Link>
        <Link
          to={routes.parent}
          className="inline-flex min-h-12 items-center justify-center gap-2 rounded-2xl border-2 border-cream-300 bg-white px-6 py-2 text-base font-semibold text-ink-700 transition-colors hover:border-saffron-400"
        >
          <ShieldCheck size={20} aria-hidden="true" />
          {t('parentArea')}
        </Link>
      </div>

      <LanguageSelector kind={state.profile ? 'display' : 'onboarding'} />

      <ul className="grid w-full max-w-xl grid-cols-1 gap-3 sm:grid-cols-3">
        {highlights.map(({ key, icon: Icon, tone }) => (
          <li
            key={key}
            className="flex items-center gap-3 rounded-2xl border border-cream-200 bg-white px-4 py-3 text-left shadow-soft sm:flex-col sm:text-center"
          >
            <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${tone}`}>
              <Icon size={22} aria-hidden="true" />
            </span>
            <span className="font-semibold text-ink-900">{t(key)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
