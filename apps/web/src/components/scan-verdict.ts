// Turns single camera frames into a steady answer: one frame can be wrong, several in a row rarely.
import type { FrameResult, ScanTarget, SeenState } from '../api/liveScan'

export const KEEP = 4 // frames that count
const AGREE = 2 // of them, before the screen says "the same" or "different"

export interface Verdict {
  kind: 'search' | 'align' | 'checking' | 'match' | 'stop'
  title: string
  hint: string
  states: Record<string, SeenState | undefined>
  sure: number // elements that are decided
}

/** `frames`: newest last. `still`: one picture that does not change, so one answer is enough. */
export function verdict(target: ScanTarget, frames: FrameResult[], still: boolean): Verdict {
  const last = frames.at(-1)
  const need = still ? 1 : AGREE
  const none = { states: {}, sure: 0 }
  if (!last || last.step === 'SEARCHING')
    return { kind: 'search', title: 'Show the label', hint: 'Hold it flat and close, so that the barcode is sharp.', ...none }
  const count = (key: string, state: SeenState) =>
    frames.filter((f) => f.elements.some((e) => e.key === key && e.state === state)).length
  const states: Verdict['states'] = {}
  for (const e of target.elements)
    states[e.key] = count(e.key, 'DIFFERENT') >= need ? 'DIFFERENT' : count(e.key, 'OK') >= need ? 'OK' : 'UNCLEAR'
  const all = Object.values(states)
  const wrong = all.filter((s) => s === 'DIFFERENT').length
  const sure = all.filter((s) => s !== 'UNCLEAR').length
  const differing = frames.filter((f) => f.code_differences.length > 0)
  if (last.other_product && differing.length >= need)
    return { kind: 'stop', title: 'Another product', hint: `This barcode belongs to ${last.other_product}.`, states, sure }
  if (frames.filter((f) => f.step === 'OTHER_LABEL').length >= need)
    return { kind: 'stop', title: 'Not the approved label', hint: 'The barcode fits, but the print around it is another version.', states, sure }
  if (wrong > 0)
    return { kind: 'stop', title: 'Do not use this label', hint: `${wrong} ${wrong === 1 ? 'part differs' : 'parts differ'} from the approved artwork, or ${wrong === 1 ? 'is' : 'are'} covered.`, states, sure }
  if (last.step === 'ALIGNING')
    return { kind: 'align', title: 'Barcode found', hint: 'Now show the whole label, a little closer.', states, sure }
  if (sure === all.length) return { kind: 'match', title: 'Matches the approved label', hint: `All ${all.length} parts are the same.`, states, sure }
  return { kind: 'checking', title: 'Checking', hint: still ? 'This picture is not sharp enough to judge every part.' : 'Hold still, a little closer.', states, sure }
}

const NAMES: Record<string, string | undefined> = {
  UDI_DI: 'Barcode', BARCODE_TEXT: 'Text beside the barcode',
  STERILE_EO: 'Sterile (ethylene oxide)', STERILE_R: 'Sterile (radiation)', STERILE_STEAM: 'Sterile (steam)',
}
export function elementName(key: string): string {
  const name = NAMES[key] ?? key.toLowerCase().split('_').map((w) => (['ce', 'mr', 'mri', 'udi', 'id'].includes(w) ? w.toUpperCase() : w)).join(' ')
  return name.charAt(0).toUpperCase() + name.slice(1)
}
const CODES = [['01', 'Product number'], ['17', 'Use by'], ['10', 'Lot']] as const
/** The barcode fields in reading order, with a name. */
export const codeRows = (codes: Record<string, string>): [string, string][] => {
  const known = CODES.filter(([ai]) => ai in codes).map(([ai, name]): [string, string] => [ai, name])
  return [...known, ...Object.keys(codes).filter((ai) => !CODES.some(([k]) => k === ai)).map((ai): [string, string] => [ai, `Field ${ai}`])]
}
/** A use-by date as 2029-05-30; everything else as it is in the barcode. */
export const codeValue = (ai: string, v: string) => (ai === '17' && /^[0-9]{6}$/.test(v) ? `20${v.slice(0, 2)}-${v.slice(2, 4)}-${v.slice(4)}` : v)
