import { useState } from 'react'
import { Button } from '../common/Button'
import { LessonFooter, MitraSays } from './LessonParts'
import { useTranslation } from '../../hooks/useTranslation'
import { useSoundEffects } from '../../hooks/useSoundEffects'
import { shuffle } from '../../utils/shuffle'

export interface FillBlankActivityProps {
  /** Words of the line in order; the blank replaces words[blankIndex]. */
  words: string[]
  blankIndex: number
  distractors: string[]
  onComplete: () => void
  onIncorrectAttempt: () => void
}

/**
 * Choose the missing word, then press Check Answer. Option order is
 * shuffled once per attempt and every option renders identically — nothing
 * reveals the correct answer before submission. Wrong answers never advance
 * and each one counts a single scored attempt.
 */
export function FillBlankActivity({
  words,
  blankIndex,
  distractors,
  onComplete,
  onIncorrectAttempt,
}: FillBlankActivityProps) {
  const { t } = useTranslation()
  const sfx = useSoundEffects()
  const correctWord = words[blankIndex]
  const [options] = useState(() => shuffle([correctWord, ...distractors]))
  const [selected, setSelected] = useState<string | null>(null)
  const [feedback, setFeedback] = useState<'correct' | 'incorrect' | null>(null)

  const solved = feedback === 'correct'

  const check = () => {
    if (!selected || solved) return
    if (selected === correctWord) {
      setFeedback('correct')
      sfx('correct')
    } else {
      setFeedback('incorrect')
      sfx('tryAgain')
      onIncorrectAttempt()
      // Require a fresh choice so repeated clicking cannot re-record.
      setSelected(null)
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <MitraSays>{t('fillBlankInstruction')}</MitraSays>

      <p className="rounded-3xl bg-white p-5 text-center text-2xl font-bold leading-relaxed text-ink-900 shadow-soft">
        {words.map((word, index) => (
          <span key={index}>
            {index === blankIndex ? (
              <span
                aria-label="blank"
                className={`mx-1 inline-block min-w-24 rounded-xl border-b-4 px-3 text-center font-extrabold ${
                  solved
                    ? 'animate-bounce-in border-leaf-500 bg-leaf-100 text-leaf-700'
                    : 'border-dashed border-saffron-500 bg-saffron-50 text-teal-700'
                }`}
              >
                {solved ? correctWord : selected ?? '﹏﹏'}
              </span>
            ) : (
              word
            )}
            {index < words.length - 1 ? ' ' : ''}
          </span>
        ))}
      </p>

      <div className="flex flex-wrap justify-center gap-3" role="radiogroup" aria-label={t('fillBlankInstruction')}>
        {options.map((option) => (
          <button
            key={option}
            type="button"
            role="radio"
            aria-checked={selected === option}
            data-testid="fill-option"
            disabled={solved}
            onClick={() => {
              setSelected(option)
              setFeedback(null)
            }}
            className={`min-h-13 rounded-2xl border-2 px-6 py-2 text-xl font-bold transition-all ${
              selected === option
                ? '-translate-y-0.5 border-teal-600 bg-teal-100 text-teal-800 shadow-[0_4px_0_0_var(--color-teal-600)]'
                : 'border-cream-300 bg-white text-ink-900 shadow-[0_4px_0_0_var(--color-cream-300)] hover:border-teal-300'
            }`}
          >
            {option}
          </button>
        ))}
      </div>

      <LessonFooter
        feedback={feedback === 'correct' ? 'correct' : feedback === 'incorrect' ? 'tryAgain' : 'none'}
        message={
          feedback === 'correct'
            ? t('correctFeedback')
            : feedback === 'incorrect'
              ? t('incorrectFeedback')
              : undefined
        }
      >
        {!solved && (
          <Button size="lg" onClick={check} disabled={!selected}>
            {t('checkAnswer')}
          </Button>
        )}
        {solved && (
          <Button size="lg" variant="success" onClick={onComplete}>
            {t('continueAction')}
          </Button>
        )}
      </LessonFooter>
    </div>
  )
}
