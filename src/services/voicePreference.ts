/**
 * The human reciter the learner last chose with "Another voice". Kept in
 * memory for this visit only: it is a listening choice, not progress, so it
 * is never written to storage.
 */
let preferredVoiceId: string | undefined
const listeners = new Set<() => void>()

export function getPreferredVoiceId(): string | undefined {
  return preferredVoiceId
}

export function setPreferredVoiceId(voiceId: string | undefined): void {
  if (voiceId === preferredVoiceId) return
  preferredVoiceId = voiceId
  for (const listener of listeners) listener()
}

export function subscribePreferredVoice(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}
