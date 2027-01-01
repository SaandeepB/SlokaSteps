import { Button } from '../common/Button'
import { Mitra } from '../common/Mitra'
import { BadgeMedal } from '../common/BadgeMedal'
import { LessonFooter } from './LessonParts'
import { useTranslation } from '../../hooks/useTranslation'
import type { Badge } from '../../types'

export interface IntroductionActivityProps {
  title: string
  theme: string
  badge: Badge
  onContinue: () => void
}

export function IntroductionActivity({
  title,
  theme,
  badge,
  onContinue,
}: IntroductionActivityProps) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col items-center gap-5 pt-2 text-center">
      <div className="relative">
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10 scale-125 rounded-full bg-saffron-200/60 blur-2xl"
        />
        <Mitra size={140} label={t('mitraAlt')} />
      </div>
      <div className="flex flex-col gap-1">
        <h2 className="text-3xl font-extrabold text-teal-700">{t('introReady')}</h2>
        <p className="text-xl font-bold text-ink-900">{title}</p>
        <p className="text-lg text-ink-700">{theme}</p>
      </div>
      <div className="flex w-full max-w-sm items-center gap-4 rounded-3xl bg-white p-4 text-left shadow-soft">
        <BadgeMedal badge={badge} earned={false} size="lg" />
        <div>
          <p className="font-bold text-ink-900">{t('badgeReward', { name: badge.name })}</p>
          <p className="text-sm text-ink-700">{t('introHint')}</p>
        </div>
      </div>
      <LessonFooter>
        <Button size="lg" onClick={onContinue}>
          {t('start')}
        </Button>
      </LessonFooter>
    </div>
  )
}
