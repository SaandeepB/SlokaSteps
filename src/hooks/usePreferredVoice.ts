import { useSyncExternalStore } from 'react'
import {
  getPreferredVoiceId,
  setPreferredVoiceId,
  subscribePreferredVoice,
} from '../services/voicePreference'

/** The session-only reciter choice shared by every Listen control. */
export function usePreferredVoice(): [string | undefined, (voiceId: string | undefined) => void] {
  const voiceId = useSyncExternalStore(
    subscribePreferredVoice,
    getPreferredVoiceId,
    getPreferredVoiceId,
  )
  return [voiceId, setPreferredVoiceId]
}
