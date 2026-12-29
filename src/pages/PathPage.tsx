import { useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Check, Flame, Lock, Play, Sparkles, Star } from 'lucide-react'
import { SLOKAS } from '../content/slokas'
import { useAppState } from '../hooks/useAppState'
import { useTranslation } from '../hooks/useTranslation'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import {
  getCompletionPercent,
  getLessonAvailability,
} from '../utils/progression'
import type { LessonAvailability } from '../utils/progression'
import { StarDisplay } from '../components/common/StarDisplay'
import { ProgressBar } from '../components/common/ProgressBar'
import { routes } from '../routes/paths'
import { todayIsoDate } from '../utils/dates'
import type { TranslationKey } from '../content/translations'
import type { Sloka } from '../types'
import { LearningModeSelector } from '../components/learn/LearningModeSelector'

const stateLabelKeys: Record<LessonAvailability, TranslationKey> = {
  locked: 'stateLocked',
  available: 'stateAvailable',
  'in-progress': 'stateInProgress',
  completed: 'stateCompleted',
  'coming-soon': 'stateComingSoon',
}

const editorialStatusKeys: Record<Sloka['contentStatus'], TranslationKey> = {
  draft: 'contentStatusDraft',
  'editorial-review': 'contentStatusReview',
  approved: 'contentStatusApproved',
}

export function PathPage() {
  const { state, dispatch } = useAppState()
  const { t } = useTranslation()
  const navigate = useNavigate()
  useDocumentTitle(t('pathTitle'))

  useEffect(() => {
    if (state.progress.lastMode !== 'slokas') {
      dispatch({ type: 'SET_LEARNING_MODE', mode: 'slokas' })
    }
  }, [dispatch, state.progress.lastMode])

  const goal = state.profile?.dailyGoalMinutes ?? 10
  const minutesToday =
    state.progress.dailyProgress.date === todayIsoDate()
      ? state.progress.dailyProgress.estimatedMinutes
      : 0

  return (
    <div className="flex flex-col gap-6 py-2">
      <div className="flex flex-col gap-4">
        <h1 className="text-3xl font-extrabold text-teal-700">{t('pathTitle')}</h1>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="flex items-center justify-between gap-3 rounded-2xl border border-cream-200 bg-white p-3 shadow-soft">
            <span className="flex items-center gap-2 font-semibold text-ink-700">
              <Sparkles size={20} aria-hidden="true" className="text-saffron-500" />
              {state.progress.totalXp} {t('xpLabel')}
            </span>
            <span className="flex items-center gap-2 font-semibold text-ink-700">
              <Flame size={20} aria-hidden="true" className="text-lotus-500" />
              {state.progress.streak.current} {t('streakLabel')}
            </span>
          </div>
          <div className="flex flex-col justify-center gap-1 rounded-2xl border border-cream-200 bg-white p-3 shadow-soft">
            <span className="text-sm font-semibold text-ink-700">
              {t('dailyGoal')}: {t('minutesToday', { done: Math.min(minutesToday, goal), goal })}
            </span>
            <ProgressBar
              value={Math.min(minutesToday, goal)}
              max={goal}
              label={t('dailyGoal')}
            />
            {minutesToday >= goal && (
              <span className="text-sm font-semibold text-leaf-700">
                {t('goalReached')}
              </span>
            )}
          </div>
        </div>
      </div>

      <LearningModeSelector
        value="slokas"
        slokasLabel={t('slokas')}
        storiesLabel={t('stories')}
        onChange={(mode) => {
          dispatch({ type: 'SET_LEARNING_MODE', mode })
          navigate(mode === 'slokas' ? routes.slokas : routes.stories)
        }}
      />

      <ol className="flex flex-col items-center gap-3 overflow-x-clip py-2">
        {SLOKAS.map((sloka, index) => (
          <PathNode key={sloka.id} sloka={sloka} offset={PATH_OFFSETS[index % PATH_OFFSETS.length]} />
        ))}
      </ol>
    </div>
  )
}

/** Horizontal offsets (px) that make the lessons wind like a trail. */
const PATH_OFFSETS = [0, 40, 64, 40, 0, -40, -64, -40]

function PathNode({ sloka, offset }: { sloka: Sloka; offset: number }) {
  const { state } = useAppState()
  const { t } = useTranslation()

  const availability = getLessonAvailability(sloka, state.progress.slokas, SLOKAS)
  const progress = state.progress.slokas[sloka.id]
  const percent = getCompletionPercent(sloka, progress)
  const stateLabel = t(stateLabelKeys[availability])
  const clickable = availability !== 'locked'
  const accessibleLabel = `${sloka.title}. ${stateLabel}. ${t(
    editorialStatusKeys[sloka.contentStatus],
  )}`

  const stateIcon = {
    locked: <Lock size={30} aria-hidden="true" />,
    available: <Play size={34} aria-hidden="true" fill="currentColor" />,
    'in-progress': <Play size={34} aria-hidden="true" fill="currentColor" />,
    completed: <Check size={36} aria-hidden="true" strokeWidth={3} />,
    'coming-soon': <Star size={30} aria-hidden="true" />,
  }[availability]

  // A round, tactile stop on the trail: colour AND icon AND label say its state.
  const stopClasses = {
    available:
      'bg-teal-600 text-white shadow-[0_6px_0_0_var(--color-teal-800)] ring-8 ring-teal-100 group-hover:bg-teal-500',
    'in-progress':
      'bg-saffron-400 text-ink-900 shadow-[0_6px_0_0_var(--color-saffron-600)] ring-8 ring-saffron-100 group-hover:bg-saffron-300',
    completed: 'bg-leaf-500 text-white shadow-[0_6px_0_0_var(--color-leaf-600)] group-hover:bg-leaf-600',
    locked: 'bg-cream-200 text-ink-500 shadow-[0_6px_0_0_var(--color-cream-300)]',
    'coming-soon':
      'border-2 border-dashed border-lavender-300 bg-lavender-100 text-lavender-700 shadow-[0_6px_0_0_var(--color-lavender-300)]',
  }[availability]

  const body = (
    <div className="group flex flex-col items-center gap-2 text-center">
      {(availability === 'available' || availability === 'in-progress') && (
        <span
          aria-hidden="true"
          className="relative mb-1 animate-gentle-float rounded-2xl border-2 border-cream-200 bg-white px-3 py-1 text-sm font-extrabold text-teal-700 shadow-soft"
        >
          {availability === 'available' ? t('start') : t('percentComplete', { percent })}
        </span>
      )}
      <span
        className={`flex h-20 w-20 items-center justify-center rounded-full transition-colors group-active:translate-y-1 ${stopClasses}`}
      >
        {stateIcon}
      </span>
      <span className="flex max-w-48 flex-col">
        <span className="text-xs font-bold text-ink-500">
          {t('lessonNumber', { n: sloka.order })} · {sloka.theme}
        </span>
        <span
          className={`text-lg font-extrabold leading-tight ${
            availability === 'locked' ? 'text-ink-500' : 'text-ink-900'
          }`}
        >
          {sloka.title}
        </span>
        {availability === 'coming-soon' && (
          <span className="text-sm font-semibold text-lavender-700">{stateLabel}</span>
        )}
      </span>
      {(progress?.bestStars ?? 0) > 0 && (
        <StarDisplay stars={progress?.bestStars ?? 0} size={18} />
      )}
    </div>
  )

  return (
    <li style={{ transform: `translateX(${offset}px)` }}>
      {clickable ? (
        <Link
          to={routes.lesson(sloka.id)}
          aria-label={accessibleLabel}
          className="block rounded-3xl p-2"
        >
          {body}
        </Link>
      ) : (
        <div aria-label={accessibleLabel} role="img" className="p-2">
          {body}
        </div>
      )}
    </li>
  )
}
