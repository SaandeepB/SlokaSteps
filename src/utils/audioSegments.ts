import type { SlokaLine } from '../types'

/** Removes the "<slokaId>-" prefix so a line id becomes its audio segment id. */
export function lineSegmentId(line: SlokaLine, slokaId?: string): string {
  return slokaId && line.id.startsWith(`${slokaId}-`) ? line.id.slice(slokaId.length + 1) : line.id
}
