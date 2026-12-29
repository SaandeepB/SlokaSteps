import { Button } from '../common/Button'
import { SlokaTextBlock } from '../common/SlokaTextBlock'
import { PlayLineControls } from '../audio/PlayLineControls'
import { LessonFooter, MitraSays } from './LessonParts'
import { useTranslation } from '../../hooks/useTranslation'
import type { SlokaLine } from '../../types'
import { lineSegmentId } from '../../utils/audioSegments'

export interface ListenActivityProps {
  line: SlokaLine
  slokaId?: string
  lineMeaning?: string
  onContinue: () => void
}

/**
 * Listen step: hear the line (normal or slow), read it, then continue.
 * When playback is unsupported the child can still read and continue.
 */
export function ListenActivity({ line, slokaId, lineMeaning, onContinue }: ListenActivityProps) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-6">
      <MitraSays>{t('listenInstruction')}</MitraSays>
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
      <div className="rounded-3xl bg-white p-5 text-center shadow-soft">
        <SlokaTextBlock
          lines={[line]}
          lineMeanings={lineMeaning ? [lineMeaning] : undefined}
          size="lg"
        />
      </div>
      <LessonFooter>
        <Button size="lg" onClick={onContinue}>
          {t('continueAction')}
        </Button>
      </LessonFooter>
    </div>
  )
}
