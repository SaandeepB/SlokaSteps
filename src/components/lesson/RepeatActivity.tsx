import { useState } from 'react'
import { Button } from '../common/Button'
import { SlokaTextBlock } from '../common/SlokaTextBlock'
import { PlayLineControls } from '../audio/PlayLineControls'
import { RecorderPanel } from '../audio/RecorderPanel'
import { LessonFooter, MitraSays } from './LessonParts'
import { lineSegmentId } from '../../utils/audioSegments'
import { useTranslation } from '../../hooks/useTranslation'
import { useSoundEffects } from '../../hooks/useSoundEffects'
import type { SlokaLine } from '../../types'

export interface RepeatActivityProps {
  line: SlokaLine
  slokaId?: string
  onContinue: () => void
  onRecordingAttempted: () => void
}

/**
 * Repeat step: the child chants the line and may record themselves.
 * Continue unlocks after a recording attempt — or immediately after any
 * microphone problem, so recording never blocks a lesson.
 */
export function RepeatActivity({
  line,
  slokaId,
  onContinue,
  onRecordingAttempted,
}: RepeatActivityProps) {
  const { t } = useTranslation()
  const sfx = useSoundEffects()
  const [attempted, setAttempted] = useState(false)
  const [recorded, setRecorded] = useState(false)

  return (
    <div className="flex flex-col gap-6">
      <MitraSays>{t('repeatInstruction')}</MitraSays>
      <div className="rounded-3xl bg-white p-5 text-center shadow-soft">
        <SlokaTextBlock lines={[line]} size="lg" />
      </div>
      <PlayLineControls
        variant="hero"
        text={line.transliteration}
        audioUrl={line.audioUrl}
        audioQuery={
          slokaId
            ? {
                contentId: slokaId,
                segmentId: lineSegmentId(line, slokaId),
                purpose: 'canonical-chant',
                language: 'sa-IN',
              }
            : undefined
        }
      />
      <div className="rounded-3xl border-2 border-dashed border-lotus-300 bg-lotus-100/40 p-5">
        <RecorderPanel
          expectedText={line.transliteration}
          expectedDevanagari={line.devanagari}
          slokaId={slokaId}
          onAttempted={() => {
            setAttempted(true)
            onRecordingAttempted()
          }}
          onRecorded={() => {
            sfx('correct')
            setRecorded(true)
          }}
        />
      </div>
      <LessonFooter
        feedback={recorded ? 'correct' : 'none'}
        message={recorded ? t('feedbackChanted') : undefined}
      >
        <Button
          size="lg"
          variant={recorded ? 'success' : 'primary'}
          onClick={onContinue}
          disabled={!attempted}
        >
          {t('continueAction')}
        </Button>
      </LessonFooter>
    </div>
  )
}
