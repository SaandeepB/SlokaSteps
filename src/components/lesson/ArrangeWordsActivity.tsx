import { useState } from 'react'
import { Button } from '../common/Button'
import { LessonFooter, MitraSays } from './LessonParts'
import { useTranslation } from '../../hooks/useTranslation'
import { useSoundEffects } from '../../hooks/useSoundEffects'
import { shuffleAvoidingOriginal } from '../../utils/shuffle'

export interface ArrangeWordsActivityProps {
  /** The words in their correct order. */
  words: string[]
  onComplete: () => void
  onIncorrectAttempt: () => void
}

interface Chip {
  /** Unique per chip — duplicate words in a line stay distinguishable. */
  chipId: number
  word: string
}

/**
 * Clickable word chips (no drag-and-drop): tap chips to build the answer,
 * tap an answer chip to return it, clear to start over. The correct order is
 * never revealed before submission and wrong sequences never advance.
 */
export function ArrangeWordsActivity({
  words,
  onComplete,
  onIncorrectAttempt,
}: ArrangeWordsActivityProps) {
  const { t } = useTranslation()
  const sfx = useSoundEffects()
  const [bank] = useState<Chip[]>(() =>
    shuffleAvoidingOriginal(words).map((word, index) => ({ chipId: index, word })),
  )
  const [answer, setAnswer] = useState<Chip[]>([])
  const [feedback, setFeedback] = useState<'correct' | 'incorrect' | null>(null)

  const solved = feedback === 'correct'
  const remaining = bank.filter(
    (chip) => !answer.some((placed) => placed.chipId === chip.chipId),
  )

  const addChip = (chip: Chip) => {
    if (solved) return
    setAnswer([...answer, chip])
    setFeedback(null)
  }

  const removeChip = (chip: Chip) => {
    if (solved) return
    setAnswer(answer.filter((placed) => placed.chipId !== chip.chipId))
    setFeedback(null)
  }

  const clearAnswer = () => {
    if (solved) return
    setAnswer([])
    setFeedback(null)
  }

  const check = () => {
    if (solved || answer.length !== words.length) return
    const isCorrect = answer.every((chip, index) => chip.word === words[index])
    if (isCorrect) {
      setFeedback('correct')
      sfx('correct')
    } else {
      setFeedback('incorrect')
      sfx('tryAgain')
      onIncorrectAttempt()
    }
  }

  return (
    <div className="flex flex-col gap-5">
      <MitraSays>{t('arrangeInstruction')}</MitraSays>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-ink-500">{t('yourAnswer')}</h3>
        <ul
          aria-label={t('yourAnswer')}
          className={`flex min-h-20 flex-wrap items-center gap-2 rounded-3xl border-2 p-3 ${
            solved
              ? 'border-leaf-500 bg-leaf-100'
              : feedback === 'incorrect'
                ? 'animate-soft-shake border-lotus-300 bg-white'
                : 'border-dashed border-cream-300 bg-white'
          }`}
        >
          {answer.map((chip, index) => (
            <li key={chip.chipId}>
              <button
                type="button"
                onClick={() => removeChip(chip)}
                aria-label={t('removeWord', { word: chip.word })}
                disabled={solved}
                className="min-h-12 animate-bounce-in rounded-2xl border-2 border-teal-600 bg-teal-100 px-4 py-1 text-lg font-bold text-teal-800 shadow-[0_3px_0_0_var(--color-teal-600)]"
              >
                {index + 1}. {chip.word}
              </button>
            </li>
          ))}
        </ul>
      </div>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-ink-500">{t('wordBank')}</h3>
        <ul aria-label={t('wordBank')} className="flex flex-wrap gap-2">
          {remaining.map((chip) => (
            <li key={chip.chipId}>
              <button
                type="button"
                onClick={() => addChip(chip)}
                aria-label={t('addWord', { word: chip.word })}
                disabled={solved}
                className="min-h-12 rounded-2xl border-2 border-cream-300 bg-white px-4 py-1 text-lg font-bold text-ink-900 shadow-[0_4px_0_0_var(--color-cream-300)] hover:border-teal-300 active:translate-y-[3px] active:shadow-none"
              >
                {chip.word}
              </button>
            </li>
          ))}
        </ul>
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
          <>
            <Button
              variant="secondary"
              onClick={clearAnswer}
              disabled={answer.length === 0}
            >
              {t('clearAnswer')}
            </Button>
            <Button
              size="lg"
              onClick={check}
              disabled={answer.length !== words.length}
            >
              {t('checkAnswer')}
            </Button>
          </>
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
