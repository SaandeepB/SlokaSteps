import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { SLOKAS } from '../content/slokas'
import { resolveAudio, validateAudioManifest } from '../services/audioManifest'
import type { AudioAsset, AudioManifest } from '../types/audio'

const PUBLIC_DIR = resolve(__dirname, '../../public')

function loadShippedManifest(): AudioManifest {
  const raw = JSON.parse(
    readFileSync(resolve(PUBLIC_DIR, 'audio/manifest.json'), 'utf8'),
  ) as unknown
  const result = validateAudioManifest(raw)
  expect(result.errors).toEqual([])
  return result.manifest
}

function chant(overrides: Partial<AudioAsset>): AudioAsset {
  return {
    id: 'x',
    contentId: 'saraswati-namastubhyam',
    segmentId: 'line-1',
    purpose: 'canonical-chant',
    language: 'sa-IN',
    source: 'vagdhenu',
    url: '/audio/slokas/generated/vagdhenu/saraswati-namastubhyam/line-1.m4a',
    version: 1,
    reviewStatus: 'approved',
    ...overrides,
  }
}

describe('Vāgdhenu chant audio', () => {
  it('ranks an approved human recording above the generated chant voice', () => {
    const resolved = resolveAudio(
      { schemaVersion: 1, generatedAt: null, assets: [
        chant({ id: 'generated', version: 3 }),
        chant({ id: 'human', source: 'human', url: '/audio/slokas/human/line-1.m4a' }),
      ] },
      {
        contentId: 'saraswati-namastubhyam',
        segmentId: 'line-1',
        purpose: 'canonical-chant',
        language: 'sa-IN',
        fallbackText: 'Saraswati',
      },
    )
    expect(resolved.kind === 'static' && resolved.asset.id).toBe('human')
  })

  it('never plays a generated chant clip that is not approved', () => {
    const resolved = resolveAudio(
      { schemaVersion: 1, generatedAt: null, assets: [chant({ reviewStatus: 'needs-review' })] },
      {
        contentId: 'saraswati-namastubhyam',
        segmentId: 'line-1',
        purpose: 'canonical-chant',
        language: 'sa-IN',
        fallbackText: 'Saraswati',
      },
    )
    expect(resolved.kind).toBe('browser-fallback')
  })

  it('ships a valid manifest whose files exist and match the lesson segments', () => {
    const manifest = loadShippedManifest()
    const generated = manifest.assets.filter((asset) => asset.source === 'vagdhenu')

    for (const asset of generated) {
      expect(existsSync(resolve(PUBLIC_DIR, `.${asset.url}`))).toBe(true)
      expect(asset.slowUrl).toBeDefined()
      expect(existsSync(resolve(PUBLIC_DIR, `.${asset.slowUrl ?? ''}`))).toBe(true)
      expect(asset.checksum).toMatch(/^[a-f0-9]{64}$/)
      expect(asset.providerMetadata?.provider).toBe('vagdhenu')

      const sloka = SLOKAS.find((item) => item.id === asset.contentId)
      expect(sloka).toBeDefined()
      const segments = [
        'full',
        ...(sloka?.lines ?? []).map((line) => line.id.slice((sloka?.id.length ?? 0) + 1)),
      ]
      expect(segments).toContain(asset.segmentId)
    }

    // Every sloka that has generated chant has a full clip and one clip per line.
    for (const contentId of new Set(generated.map((asset) => asset.contentId))) {
      const sloka = SLOKAS.find((item) => item.id === contentId)
      const segments = new Set(
        generated.filter((asset) => asset.contentId === contentId).map((a) => a.segmentId),
      )
      expect(segments.has('full')).toBe(true)
      expect(segments.size).toBe((sloka?.lines.length ?? 0) + 1)
    }
  })
})
