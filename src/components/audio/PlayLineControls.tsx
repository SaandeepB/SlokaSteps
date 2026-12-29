import { useEffect, useMemo, useState } from 'react'
import { Pause, Play, RotateCcw, Square, Turtle, UsersRound, Volume2 } from 'lucide-react'
import { Button } from '../common/Button'
import { useLinePlayback } from '../../hooks/useLinePlayback'
import { useTranslation } from '../../hooks/useTranslation'
import {
  EMPTY_AUDIO_MANIFEST,
  listHumanVoices,
  loadAudioManifest,
  resolveAudio,
} from '../../services/audioManifest'
import type { AudioAssetQuery, AudioLanguage, AudioManifest } from '../../types/audio'
import { FEATURE_FLAGS } from '../../config/featureFlags'
import { usePreferredVoice } from '../../hooks/usePreferredVoice'

export interface PlayLineControlsProps {
  /** Text handed to the prototype practice voice. */
  text: string
  /** Reviewed local audio asset attached directly to a line (legacy V1 field). */
  audioUrl?: string
  /** Stable manifest lookup. Reviewed assets resolve before browser speech. */
  audioQuery?: Omit<AudioAssetQuery, 'mode' | 'fallbackText'>
  /** Language used by the visibly labelled browser fallback. */
  language?: AudioLanguage
  /** Label for the main play button; defaults to "Listen". */
  playLabelKey?: 'listen' | 'listenFull'
  onPlaybackStateChange?: (state: 'idle' | 'playing' | 'paused') => void
  /** "hero": a big round speaker button for lesson steps. */
  variant?: 'default' | 'hero'
}

/**
 * Listen / replay / play-slowly / stop controls. Only one utterance plays at
 * a time, playback cancels on unmount, and an unsupported browser shows a
 * friendly fallback while still letting the child continue.
 */
export function PlayLineControls({
  text,
  audioUrl,
  audioQuery,
  language = 'sa-IN',
  playLabelKey = 'listen',
  onPlaybackStateChange,
  variant = 'default',
}: PlayLineControlsProps) {
  const { t } = useTranslation()
  const speechAllowed = FEATURE_FLAGS.browserSpeechFallbackEnabled
  const [preferredVoiceId, setPreferredVoiceId] = usePreferredVoice()
  const [manifest, setManifest] = useState<AudioManifest>(EMPTY_AUDIO_MANIFEST)
  const [manifestLoadState, setManifestLoadState] = useState<
    'not-requested' | 'loading' | 'ready'
  >(audioQuery ? 'loading' : 'not-requested')
  const [hasPlayed, setHasPlayed] = useState(false)
  const shouldLoadManifest = audioQuery !== undefined
  const isManifestLoading =
    shouldLoadManifest && manifestLoadState !== 'ready'

  useEffect(() => {
    if (!shouldLoadManifest) return
    let active = true
    void loadAudioManifest()
      // loadAudioManifest currently resolves to an empty manifest on failure;
      // keep this defensive fallback so a future loader cannot strand controls.
      .catch(() => EMPTY_AUDIO_MANIFEST)
      .then((loaded) => {
        if (!active) return
        setManifest(loaded)
        setManifestLoadState('ready')
      })
    return () => {
      active = false
    }
  }, [shouldLoadManifest])

  const normalResolution = useMemo(
    () =>
      audioQuery
        ? resolveAudio(manifest, {
            ...audioQuery,
            mode: 'normal',
            fallbackText: text,
            allowBrowserFallback: speechAllowed,
            preferredVoiceId,
          })
        : null,
    [audioQuery, manifest, preferredVoiceId, speechAllowed, text],
  )
  const humanVoices = useMemo(
    () => (audioQuery ? listHumanVoices(manifest, audioQuery) : []),
    [audioQuery, manifest],
  )
  const reviewedUrl = normalResolution?.kind === 'static' ? normalResolution.url : audioUrl
  const {
    supported,
    playing,
    playbackFailed,
    paused,
    play,
    stop,
    pause,
    resume,
  } = useLinePlayback(reviewedUrl)
  const hasNoRecording =
    typeof audioUrl !== 'string' &&
    (normalResolution === null ? !speechAllowed : normalResolution.kind === 'unavailable')
  const isUnavailable = hasNoRecording

  useEffect(() => {
    onPlaybackStateChange?.(
      playing === null ? 'idle' : paused ? 'paused' : 'playing',
    )
  }, [onPlaybackStateChange, paused, playing])

  if (!isManifestLoading && (!supported || isUnavailable)) {
    return (
      <p role="status" className="rounded-xl bg-sky-100 p-3 text-ink-700">
        {isUnavailable && !speechAllowed ? t('chantAudioComingSoon') : t('speechUnavailable')}
      </p>
    )
  }

  const startPlayback = (mode: 'normal' | 'slow') => {
    if (isManifestLoading) return
    const resolution = audioQuery
      ? resolveAudio(manifest, {
          ...audioQuery,
          mode,
          fallbackText: text,
          allowBrowserFallback: speechAllowed,
          preferredVoiceId,
        })
      : null
    if (resolution?.kind === 'unavailable' && !audioUrl) return
    if (!resolution && !audioUrl && !speechAllowed) return

    setHasPlayed(true)
    if (resolution?.kind === 'static') {
      play(text, mode, resolution.url, {
        language: audioQuery?.language ?? language,
        rate: resolution.playbackRate,
      })
      return
    }
    play(text, mode, audioUrl, {
      language: resolution?.kind === 'browser-fallback' ? resolution.language : language,
      rate:
        resolution?.kind === 'browser-fallback'
          ? resolution.playbackRate
          : undefined,
    })
  }

  const currentAsset = normalResolution?.kind === 'static' ? normalResolution.asset : null
  const switchVoice = () => {
    const current = currentAsset?.voiceId
    const index = current ? humanVoices.indexOf(current) : -1
    setPreferredVoiceId(humanVoices[(index + 1) % humanVoices.length])
  }
  const voiceNote =
    currentAsset?.source === 'human' && currentAsset.credit
      ? t('voiceNoteHuman', { name: currentAsset.credit.performer })
      : currentAsset?.source === 'vagdhenu'
        ? t('voiceNoteChant')
        : t('voiceNote')

  if (variant === 'hero') {
    const isPlaying = playing !== null
    return (
      <div className="flex flex-col items-center gap-3" aria-busy={isManifestLoading}>
        <div className="flex items-end justify-center gap-6">
          <button
            type="button"
            onClick={() => (isPlaying ? stop() : startPlayback('normal'))}
            disabled={isManifestLoading}
            className="group flex flex-col items-center gap-2 disabled:opacity-50"
          >
            <span
              className={`relative flex h-24 w-24 items-center justify-center rounded-full bg-teal-600 text-white shadow-[0_6px_0_0_var(--color-teal-800)] transition-transform group-hover:bg-teal-500 group-active:translate-y-1 group-active:shadow-[0_2px_0_0_var(--color-teal-800)] ${
                isPlaying && playing === 'normal' ? 'ring-8 ring-teal-200' : ''
              }`}
            >
              {isPlaying && playing === 'normal' ? (
                <Square size={34} aria-hidden="true" fill="currentColor" />
              ) : (
                <Volume2 size={42} aria-hidden="true" />
              )}
            </span>
            <span className="text-base font-bold text-teal-800">
              {isPlaying && playing === 'normal'
                ? t('stop')
                : t(hasPlayed ? 'replay' : playLabelKey)}
            </span>
          </button>
          <button
            type="button"
            onClick={() => (isPlaying ? stop() : startPlayback('slow'))}
            disabled={isManifestLoading}
            className="group flex flex-col items-center gap-2 disabled:opacity-50"
          >
            <span
              className={`flex h-16 w-16 items-center justify-center rounded-full bg-saffron-300 text-ink-900 shadow-[0_5px_0_0_var(--color-saffron-600)] transition-transform group-hover:bg-saffron-400 group-active:translate-y-1 group-active:shadow-[0_1px_0_0_var(--color-saffron-600)] ${
                playing === 'slow' ? 'ring-8 ring-saffron-200' : ''
              }`}
            >
              {playing === 'slow' ? (
                <Square size={24} aria-hidden="true" fill="currentColor" />
              ) : (
                <Turtle size={30} aria-hidden="true" />
              )}
            </span>
            <span className="text-sm font-bold text-ink-700">
              {playing === 'slow' ? t('stop') : t('slowPlay')}
            </span>
          </button>
        </div>
        {humanVoices.length > 1 && !isPlaying && (
          <button
            type="button"
            onClick={switchVoice}
            className="inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-sm font-bold text-teal-700 hover:bg-teal-100"
          >
            <UsersRound size={18} aria-hidden="true" />
            {t('anotherVoice')}
          </button>
        )}
        {playbackFailed && (
          <p role="status" className="rounded-xl bg-sky-100 p-3 text-sm text-ink-700">
            {t('playbackError')}
          </p>
        )}
        <p className="text-center text-xs text-ink-500" aria-live="polite">
          {voiceNote}
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-2" aria-busy={isManifestLoading}>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          size="lg"
          onClick={() => startPlayback('normal')}
          disabled={isManifestLoading || playing !== null}
        >
          {hasPlayed ? (
            <RotateCcw size={22} aria-hidden="true" />
          ) : (
            <Play size={22} aria-hidden="true" />
          )}
          {t(hasPlayed ? 'replay' : playLabelKey)}
        </Button>
        <Button
          variant="secondary"
          onClick={() => startPlayback('slow')}
          disabled={isManifestLoading || playing !== null}
        >
          <Turtle size={20} aria-hidden="true" />
          {t('slowPlay')}
        </Button>
        {humanVoices.length > 1 && playing === null && (
          <Button variant="secondary" onClick={switchVoice} disabled={isManifestLoading}>
            <UsersRound size={20} aria-hidden="true" />
            {t('anotherVoice')}
          </Button>
        )}
        {playing !== null && (
          <>
            <Button variant="secondary" onClick={paused ? resume : pause}>
              {paused ? (
                <Play size={18} aria-hidden="true" />
              ) : (
                <Pause size={18} aria-hidden="true" />
              )}
              {t(paused ? 'resumeAudio' : 'pauseAudio')}
            </Button>
            <Button variant="secondary" onClick={stop}>
              <Square size={18} aria-hidden="true" />
              {t('stop')}
            </Button>
          </>
        )}
      </div>
      {playbackFailed && (
        <p role="status" className="rounded-xl bg-sky-100 p-3 text-sm text-ink-700">
          {t('playbackError')}
        </p>
      )}
      <p className="text-xs text-ink-500" aria-live="polite">
        {voiceNote}
      </p>
    </div>
  )
}
