import { useCallback } from 'react'
import { useAppState } from './useAppState'
import { playSoundEffect, type SoundEffect } from '../services/soundEffects'

/** Feedback chimes, muted in calm mode. */
export function useSoundEffects(): (effect: SoundEffect) => void {
  const { state } = useAppState()
  const muted = state.preferences.calmMode
  return useCallback(
    (effect: SoundEffect) => {
      if (!muted) playSoundEffect(effect)
    },
    [muted],
  )
}
