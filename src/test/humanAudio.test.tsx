import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SLOKAS } from '../content/slokas'
import { PlayLineControls } from '../components/audio/PlayLineControls'
import {
  clearAudioManifestCache,
  listHumanVoices,
  resolveAudio,
  validateAudioManifest,
} from '../services/audioManifest'
import { setPreferredVoiceId } from '../services/voicePreference'
import type { AudioAsset, AudioAssetQuery, AudioManifest } from '../types/audio'
import { renderWithProviders } from './testUtils'

const PUBLIC_DIR = resolve(__dirname, '../../public')

const query: AudioAssetQuery = {
  contentId: 'guru-brahma',
  segmentId: 'full',
  purpose: 'canonical-chant',
  language: 'sa-IN',
}

function asset(overrides: Partial<AudioAsset>): AudioAsset {
  return {
    id: 'x',
    contentId: 'guru-brahma',
    segmentId: 'full',
    purpose: 'canonical-chant',
    language: 'sa-IN',
    source: 'human',
    url: '/audio/slokas/human/a/guru-brahma/full.m4a',
    version: 1,
    reviewStatus: 'approved',
    ...overrides,
  }
}

const reciterA = asset({
  id: 'a',
  voiceId: 'reciter-a',
  credit: { performer: 'Reciter A', license: 'CC0 1.0', sourceUrl: 'https://example.org/a' },
})
const reciterB = asset({
  id: 'b',
  voiceId: 'reciter-b',
  url: '/audio/slokas/human/b/guru-brahma/full.m4a',
  credit: { performer: 'Reciter B', license: 'Public Domain Mark 1.0', sourceUrl: 'https://example.org/b' },
})
const generated = asset({
  id: 'g',
  source: 'vagdhenu',
  voiceId: 'vagdhenu',
  version: 5,
  url: '/audio/slokas/generated/vagdhenu/guru-brahma/full.m4a',
  slowUrl: '/audio/slokas/generated/vagdhenu/guru-brahma/full-slow.m4a',
})

function manifest(assets: AudioAsset[]): AudioManifest {
  return { schemaVersion: 1, generatedAt: null, assets }
}

afterEach(() => {
  setPreferredVoiceId(undefined)
  clearAudioManifestCache()
  vi.unstubAllGlobals()
})

describe('human reciter recordings', () => {
  it('outrank the generated voice and slow down gently without a slow file', () => {
    const normal = resolveAudio(manifest([generated, reciterA]), { ...query, mode: 'normal' })
    expect(normal.kind === 'static' && normal.asset.id).toBe('a')
    const slow = resolveAudio(manifest([generated, reciterA]), { ...query, mode: 'slow' })
    expect(slow.kind === 'static' && slow.playbackRate).toBe(0.8)
    const generatedSlow = resolveAudio(manifest([generated]), { ...query, mode: 'slow' })
    expect(generatedSlow.kind === 'static' && generatedSlow.playbackRate).toBe(1)
  })

  it('lets the learner pick another reciter, and ignores an unknown choice', () => {
    const all = manifest([generated, reciterA, reciterB])
    expect(listHumanVoices(all, query)).toEqual(['reciter-a', 'reciter-b'])
    const picked = resolveAudio(all, { ...query, preferredVoiceId: 'reciter-b' })
    expect(picked.kind === 'static' && picked.asset.id).toBe('b')
    const unknown = resolveAudio(all, { ...query, preferredVoiceId: 'nobody' })
    expect(unknown.kind === 'static' && unknown.asset.source).toBe('human')
    // A generated voice is never offered as a "reciter".
    expect(listHumanVoices(manifest([generated, reciterA]), query)).toEqual(['reciter-a'])
  })

  it('rejects a credit without an https source', () => {
    const result = validateAudioManifest(
      manifest([asset({ credit: { performer: 'X', license: 'CC0', sourceUrl: 'http://x' } })]),
    )
    expect(result.manifest.assets).toHaveLength(0)
    expect(result.errors[0]).toMatch(/credit/)
  })

  it('names the reciter and switches voice with "Another voice"', async () => {
    const user = userEvent.setup()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify(manifest([generated, reciterA, reciterB])), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    )
    clearAudioManifestCache()
    const view = renderWithProviders(
      <PlayLineControls text="गुरुर्ब्रह्मा" audioQuery={query} playLabelKey="listenFull" />,
    )
    expect(await screen.findByText('Chanted by Reciter A.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Another voice' }))
    expect(await screen.findByText('Chanted by Reciter B.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Another voice' }))
    expect(await screen.findByText('Chanted by Reciter A.')).toBeInTheDocument()
    view.unmount()
  })
})

describe('shipped human recordings', () => {
  const raw = JSON.parse(
    readFileSync(resolve(PUBLIC_DIR, 'audio/manifest.json'), 'utf8'),
  ) as unknown
  const shipped = validateAudioManifest(raw).manifest
  const human = shipped.assets.filter((item) => item.source === 'human')

  it('exist, carry a commercial-use credit and cover every lesson segment per reciter', () => {
    expect(human.length).toBeGreaterThan(0)
    for (const item of human) {
      expect(existsSync(resolve(PUBLIC_DIR, `.${item.url}`))).toBe(true)
      expect(item.url.startsWith('/audio/slokas/human/')).toBe(true)
      expect(item.checksum).toMatch(/^[a-f0-9]{64}$/)
      expect(item.voiceId).toBeTruthy()
      expect(item.credit?.performer).toBeTruthy()
      expect(item.credit?.sourceUrl).toMatch(/^https:\/\//)
      expect(item.credit?.license).not.toMatch(/\b(NC|ND)\b|non-?commercial|no-?deriv/i)
    }
    const sets = new Map<string, Set<string>>()
    for (const item of human) {
      const key = `${item.contentId}|${item.voiceId ?? ''}`
      sets.set(key, (sets.get(key) ?? new Set()).add(item.segmentId))
    }
    for (const [key, segments] of sets) {
      const sloka = SLOKAS.find((item) => item.id === key.split('|')[0])
      expect(sloka).toBeDefined()
      const expected = [
        'full',
        ...(sloka?.lines ?? []).map((line) => line.id.slice((sloka?.id.length ?? 0) + 1)),
      ]
      expect([...segments].sort()).toEqual([...expected].sort())
    }
  })
})
