import type { ReactNode } from 'react'
import { CheckCircle2, Heart } from 'lucide-react'
import { Mitra } from '../common/Mitra'
import { useTranslation } from '../../hooks/useTranslation'

/**
 * Mitra gives the step's instruction in a speech bubble, so a lesson reads
 * like a guide talking to the child rather than a form label.
 */
export function MitraSays({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-end gap-3">
      <div className="shrink-0">
        <Mitra size={64} decorative float={false} />
      </div>
      <div className="relative rounded-3xl rounded-bl-md border-2 border-cream-200 bg-white px-4 py-3 text-lg font-semibold leading-snug text-ink-900 shadow-soft">
        {children}
      </div>
    </div>
  )
}

export type LessonFeedback = 'none' | 'correct' | 'tryAgain'

export interface LessonFooterProps {
  feedback?: LessonFeedback
  /** Spoken/visible feedback detail under the headline. */
  message?: string
  /** The step's main action(s), e.g. Check or Continue. */
  children: ReactNode
}

/**
 * The bottom action bar of every lesson step. It turns green with a short
 * cheer when an answer is right, and soft pink with encouragement when it is
 * not. Feedback is always text plus an icon, never colour alone, and is
 * announced through a live region.
 */
export function LessonFooter({ feedback = 'none', message, children }: LessonFooterProps) {
  const { t } = useTranslation()
  const tone =
    feedback === 'correct'
      ? 'border-leaf-300 bg-leaf-100'
      : feedback === 'tryAgain'
        ? 'border-lotus-300 bg-lotus-100'
        : 'border-cream-200 bg-white/95 backdrop-blur'
  return (
    <div className="fixed inset-x-0 bottom-0 z-30">
      <div
        key={feedback}
        className={`border-t-2 ${tone} ${feedback === 'none' ? '' : 'animate-slide-up'}`}
      >
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-3 px-4 pt-4 pb-[max(1rem,env(safe-area-inset-bottom))] sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div role="status" aria-live="polite" className="min-h-0">
            {feedback === 'correct' && (
              <div className="flex items-center gap-3 text-leaf-700">
                <CheckCircle2 size={36} aria-hidden="true" className="animate-bounce-in shrink-0" />
                <div>
                  <p className="text-xl font-extrabold">{t('feedbackCorrectTitle')}</p>
                  {message && <p className="font-semibold">{message}</p>}
                </div>
              </div>
            )}
            {feedback === 'tryAgain' && (
              <div className="flex items-center gap-3 text-lotus-700">
                <Heart size={32} aria-hidden="true" className="shrink-0" />
                <div>
                  <p className="text-xl font-extrabold">{t('feedbackTryAgainTitle')}</p>
                  {message && <p className="font-semibold">{message}</p>}
                </div>
              </div>
            )}
          </div>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end [&>button]:w-full sm:[&>button]:w-auto sm:[&>button]:min-w-40">
            {children}
          </div>
        </div>
      </div>
    </div>
  )
}
