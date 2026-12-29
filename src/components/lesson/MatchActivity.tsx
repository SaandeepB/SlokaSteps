import { useState } from 'react'
import { Check } from 'lucide-react'
import { Button } from '../common/Button'
import { LessonFooter, MitraSays } from './LessonParts'
import { useTranslation } from '../../hooks/useTranslation'
import { useSoundEffects } from '../../hooks/useSoundEffects'
import { shuffle } from '../../utils/shuffle'

export interface MatchItem {
  id: string
  phrase: string
  meaning: string
}

export interface MatchActivityProps {
  items: MatchItem[]
  onComplete: () => void
  onIncorrectAttempt: () => void
}

/**
 * Two-step clickable matching (no drag-and-drop): tap a phrase, then tap its
 * meaning. Correct pairs stay completed with a checkmark + text; incorrect
 * pairs reset gently and count one scored attempt. Wrong answers never
 * advance the activity.
 */
export function MatchActivity({
  items,
  onComplete,
  onIncorrectAttempt,
}: MatchActivityProps) {
  const { t, language } = useTranslation()
  const sfx = useSoundEffects()
  const [shakeId, setShakeId] = useState<string | null>(null)
  const [meaningOrder] = useState(() => shuffle(items.map((item) => item.id)))
  const [selectedPhrase, setSelectedPhrase] = useState<string | null>(null)
  const [matched, setMatched] = useState<Set<string>>(new Set())
  const [feedback, setFeedback] = useState<'correct' | 'incorrect' | null>(null)

  const allMatched = matched.size === items.length

  const onMeaningClick = (meaningId: string) => {
    if (!selectedPhrase || matched.has(meaningId)) return
    if (meaningId === selectedPhrase) {
      const next = new Set(matched)
      next.add(meaningId)
      setMatched(next)
      setFeedback('correct')
      sfx(next.size === items.length ? 'complete' : 'correct')
    } else {
      setFeedback('incorrect')
      setShakeId(meaningId)
      sfx('tryAgain')
      onIncorrectAttempt()
    }
    setSelectedPhrase(null)
  }

  return (
    <div className="flex flex-col gap-5">
      <MitraSays>{t('matchInstruction')}</MitraSays>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <ul className="flex flex-col gap-3">
          {items.map((item) => {
            const isMatched = matched.has(item.id)
            const isSelected = selectedPhrase === item.id
            return (
              <li key={item.id}>
                <button
                  type="button"
                  disabled={isMatched}
                  aria-pressed={isSelected}
                  onClick={() => {
                    setSelectedPhrase(isSelected ? null : item.id)
                    setFeedback(null)
                  }}
                  className={`w-full rounded-2xl border-2 p-4 text-left text-lg font-bold transition-all ${
                    isMatched
                      ? 'animate-bounce-in border-leaf-500 bg-leaf-100 text-ink-700 shadow-none'
                      : isSelected
                        ? '-translate-y-0.5 border-teal-600 bg-teal-100 text-teal-800 shadow-[0_4px_0_0_var(--color-teal-600)]'
                        : 'border-cream-300 bg-white text-ink-900 shadow-[0_4px_0_0_var(--color-cream-300)] hover:border-teal-300'
                  }`}
                >
                  <span className="flex items-center justify-between gap-2">
                    <span>{item.phrase}</span>
                    {isMatched && (
                      <span className="inline-flex items-center gap-1 text-sm font-semibold text-leaf-700">
                        <Check size={16} aria-hidden="true" />
                        {t('matchedLabel')}
                      </span>
                    )}
                  </span>
                </button>
              </li>
            )
          })}
        </ul>

        <ul className="flex flex-col gap-3">
          {meaningOrder.map((meaningId) => {
            const item = items.find((candidate) => candidate.id === meaningId)
            if (!item) return null
            const isMatched = matched.has(meaningId)
            return (
              <li key={meaningId}>
                <button
                  type="button"
                  disabled={isMatched || !selectedPhrase}
                  onClick={() => onMeaningClick(meaningId)}
                  lang={language}
                  onAnimationEnd={() => setShakeId(null)}
                  className={`w-full rounded-2xl border-2 p-4 text-left text-base font-semibold transition-all ${
                    shakeId === meaningId ? 'animate-soft-shake border-lotus-300 ' : ''
                  }${
                    isMatched
                      ? 'animate-bounce-in border-leaf-500 bg-leaf-100 text-ink-700'
                      : selectedPhrase
                        ? 'border-lavender-300 bg-white text-ink-900 shadow-[0_4px_0_0_var(--color-lavender-300)] hover:border-lavender-500'
                        : 'border-cream-200 bg-cream-50 text-ink-700'
                  }`}
                >
                  <span className="flex items-center justify-between gap-2">
                    {item.meaning}
                    {isMatched && (
                      <Check size={16} aria-hidden="true" className="text-leaf-700" />
                    )}
                  </span>
                </button>
              </li>
            )
          })}
        </ul>
      </div>

      <LessonFooter
        feedback={allMatched ? 'correct' : feedback === 'incorrect' ? 'tryAgain' : 'none'}
        message={
          allMatched
            ? t('correctFeedback')
            : feedback === 'incorrect'
              ? t('incorrectFeedback')
              : undefined
        }
      >
        <Button
          size="lg"
          variant={allMatched ? 'success' : 'primary'}
          onClick={onComplete}
          disabled={!allMatched}
        >
          {t('continueAction')}
        </Button>
      </LessonFooter>
    </div>
  )
}
