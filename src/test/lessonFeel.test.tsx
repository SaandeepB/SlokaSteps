import { afterEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { FillBlankActivity } from '../components/lesson/FillBlankActivity'
import { RepeatActivity } from '../components/lesson/RepeatActivity'
import { en } from '../content/translations/en'
import { makeStateWithProfile, renderWithProviders } from './testUtils'

/** Counts oscillators started, i.e. chime notes played. */
function installFakeAudioContext() {
  const started = vi.fn()
  class FakeContext {
    state = 'running'
    currentTime = 0
    destination = {}
    resume = vi.fn()
    createOscillator() {
      return {
        type: 'sine',
        frequency: { value: 0 },
        connect: (node: unknown) => node,
        start: started,
        stop: vi.fn(),
      }
    }
    createGain() {
      return {
        gain: { setValueAtTime: vi.fn(), exponentialRampToValueAtTime: vi.fn() },
        connect: (node: unknown) => node,
      }
    }
  }
  vi.stubGlobal('AudioContext', FakeContext)
  return started
}

afterEach(() => {
  vi.unstubAllGlobals()
})

function renderFill(calmMode: boolean) {
  const state = makeStateWithProfile()
  state.preferences.calmMode = calmMode
  return renderWithProviders(
    <FillBlankActivity
      words={['Saraswati', 'Namastubhyam', 'Varade']}
      blankIndex={1}
      distractors={['Sada']}
      onComplete={() => {}}
      onIncorrectAttempt={() => {}}
    />,
    { state },
  )
}

describe('lesson feedback bar', () => {
  it('cheers a right answer in text, not colour alone, then offers Continue', async () => {
    const user = userEvent.setup()
    renderFill(true)
    await user.click(screen.getByRole('radio', { name: 'Namastubhyam' }))
    await user.click(screen.getByRole('button', { name: 'Check Answer' }))
    expect(screen.getByText(en.strings.feedbackCorrectTitle)).toBeInTheDocument()
    expect(screen.getByText(en.strings.correctFeedback)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled()
  })

  it('encourages after a wrong answer without advancing', async () => {
    const user = userEvent.setup()
    renderFill(true)
    await user.click(screen.getByRole('radio', { name: 'Sada' }))
    await user.click(screen.getByRole('button', { name: 'Check Answer' }))
    expect(screen.getByText(en.strings.feedbackTryAgainTitle)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Continue' })).not.toBeInTheDocument()
  })
})

describe('feedback chimes', () => {
  it('play a short synthesised chime when calm mode is off', async () => {
    const started = installFakeAudioContext()
    const user = userEvent.setup()
    renderFill(false)
    await user.click(screen.getByRole('radio', { name: 'Namastubhyam' }))
    await user.click(screen.getByRole('button', { name: 'Check Answer' }))
    expect(started).toHaveBeenCalled()
  })

  it('stay silent in calm mode', async () => {
    const started = installFakeAudioContext()
    const user = userEvent.setup()
    renderFill(true)
    await user.click(screen.getByRole('radio', { name: 'Namastubhyam' }))
    await user.click(screen.getByRole('button', { name: 'Check Answer' }))
    expect(started).not.toHaveBeenCalled()
  })
})

describe('repeat step honesty', () => {
  it('unlocks Continue when the microphone is unavailable but does not praise a chant it never heard', async () => {
    renderWithProviders(
      <RepeatActivity
        line={{ id: 'l1', devanagari: 'सरस्वति', transliteration: 'Saraswati' }}
        onContinue={() => {}}
        onRecordingAttempted={() => {}}
      />,
    )
    expect(await screen.findByRole('button', { name: 'Continue' })).toBeEnabled()
    expect(screen.queryByText(en.strings.feedbackChanted)).not.toBeInTheDocument()
    expect(screen.queryByText(en.strings.feedbackCorrectTitle)).not.toBeInTheDocument()
  })
})
