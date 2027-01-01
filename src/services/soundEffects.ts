/**
 * Tiny feedback chimes synthesised with Web Audio: no audio files, no network,
 * and nothing is recorded. They play only in response to a tap (browsers
 * require a user gesture), are short and quiet, and stay silent when Web Audio
 * is unavailable. Callers decide whether sounds are wanted (calm mode mutes).
 */
export type SoundEffect = 'correct' | 'tryAgain' | 'complete'

interface Note {
  /** Frequency in Hz. */
  f: number
  /** Start offset in seconds. */
  at: number
  /** Length in seconds. */
  len: number
}

const EFFECTS: Record<SoundEffect, { wave: OscillatorType; gain: number; notes: Note[] }> = {
  // A bright rising third, like a small temple bell.
  correct: {
    wave: 'sine',
    gain: 0.14,
    notes: [
      { f: 659.25, at: 0, len: 0.35 },
      { f: 987.77, at: 0.09, len: 0.5 },
    ],
  },
  // Soft and low: "let's try again", never a buzzer.
  tryAgain: {
    wave: 'triangle',
    gain: 0.09,
    notes: [
      { f: 392.0, at: 0, len: 0.18 },
      { f: 329.63, at: 0.12, len: 0.28 },
    ],
  },
  // A short arpeggio for finishing a lesson.
  complete: {
    wave: 'sine',
    gain: 0.12,
    notes: [
      { f: 523.25, at: 0, len: 0.3 },
      { f: 659.25, at: 0.1, len: 0.3 },
      { f: 783.99, at: 0.2, len: 0.35 },
      { f: 1046.5, at: 0.3, len: 0.6 },
    ],
  },
}

type AudioContextCtor = new () => AudioContext

let context: AudioContext | null = null

function getContext(): AudioContext | null {
  if (context) return context
  if (typeof window === 'undefined') return null
  const Ctor =
    (window as unknown as { AudioContext?: AudioContextCtor }).AudioContext ??
    (window as unknown as { webkitAudioContext?: AudioContextCtor }).webkitAudioContext
  if (!Ctor) return null
  try {
    context = new Ctor()
  } catch {
    context = null
  }
  return context
}

export function playSoundEffect(effect: SoundEffect): void {
  const ctx = getContext()
  if (!ctx) return
  try {
    if (ctx.state === 'suspended') void ctx.resume()
    const spec = EFFECTS[effect]
    const start = ctx.currentTime + 0.01
    for (const note of spec.notes) {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = spec.wave
      osc.frequency.value = note.f
      const t0 = start + note.at
      gain.gain.setValueAtTime(0.0001, t0)
      gain.gain.exponentialRampToValueAtTime(spec.gain, t0 + 0.015)
      gain.gain.exponentialRampToValueAtTime(0.0001, t0 + note.len)
      osc.connect(gain).connect(ctx.destination)
      osc.start(t0)
      osc.stop(t0 + note.len + 0.02)
    }
  } catch {
    // A feedback chime is never worth an error.
  }
}
