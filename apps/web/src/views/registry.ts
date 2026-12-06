// Every view in the navigation, with the requirement it serves. Each stays PLANNED until real
// code backs it. The four P0 views (FR-70…FR-73) are BUILT as of Phase 4.
export type BuildState = 'BUILT' | 'PLANNED'

export interface ViewDef {
  id: string
  requirement: string
  title: string
  persona: string
  purpose: string
  state: BuildState
  phase: string
}

export const VIEWS: ViewDef[] = [
  {
    id: 'impact',
    requirement: 'FR-70',
    title: 'Impact Workspace',
    persona: 'Product owner + RA',
    purpose:
      'Before/after facts, affected and unaffected variants, UNMET / ORPHAN_REVIEW / VALUE_DRIFT / JUSTIFICATION_DRIFT tabs with rule references, and the where-used baseline side by side.',
    state: 'BUILT',
    phase: 'Phase 2',
  },
  {
    id: 'studio',
    requirement: 'FR-71',
    title: 'Label Studio',
    persona: 'Label engineer',
    purpose:
      'Pick a variant and context, generate a draft from approved phrases, view the artwork, redline and phrase approval status.',
    state: 'BUILT',
    phase: 'Phase 3',
  },
  {
    id: 'validation',
    requirement: 'FR-72',
    title: 'Validation & Judge Mode',
    persona: 'QA / judge',
    purpose:
      'Check details, decoded barcode vs expected values, bounded fault injection in a sandbox, and the release gate blocking.',
    state: 'BUILT',
    phase: 'Phase 3',
  },
  {
    id: 'review',
    requirement: 'FR-73',
    title: 'Review & Evidence',
    persona: 'RA / QA / auditor',
    purpose:
      'Separate RA and QA decisions on the same artifact hash, state history, “Why am I here?” trace, evidence pack download and ledger check.',
    state: 'BUILT',
    phase: 'Phase 4',
  },
  {
    id: 'check',
    requirement: 'FR-45 (ADR-029)',
    title: 'Compliance Check',
    persona: 'Anyone signed in',
    purpose:
      'Upload any label PDF and pick its variant: each required element is looked for in the file, the GS1 barcode is decoded from the page image, and anything unreadable goes to review. Advisory, rule-based, audited.',
    state: 'BUILT',
    phase: 'Case study approach #2',
  },
  {
    id: 'compare',
    requirement: 'FR-46 (ADR-030)',
    title: 'Artwork Compare',
    persona: 'Anyone signed in',
    purpose:
      'Upload revised artwork and compare it with the approved version (an upload or a released revision): text changes, barcode changes, layout shifts and graphic changes, highlighted on both pages. Descriptive, advisory, audited.',
    state: 'BUILT',
    phase: 'Case study approach #4',
  },
  {
    id: 'translations',
    requirement: 'FR-47 (ADR-031)',
    title: 'Translation Check',
    persona: 'Anyone signed in',
    purpose:
      'EN/DE/FR consistency: the same numbers, units and codes, glossary terms, every element in every language, translations present and approved; and a proposed translation checked before approval. Not a judgement of meaning.',
    state: 'BUILT',
    phase: 'Case study approach #6',
  },
  {
    id: 'sources',
    requirement: 'FR-48 (ADR-032)',
    title: 'Source Re-check',
    persona: 'RA / anyone signed in',
    purpose:
      'On request, compare the official text the rules cite (eCFR, EU MDR) with a newer saved version: clause differences, the rules citing a changed clause and the labels those rules shape today. Offline, advisory, audited; not continuous monitoring.',
    state: 'BUILT',
    phase: 'Case study approach #5',
  },
  {
    id: 'risk',
    requirement: 'FR-49 (ADR-033)',
    title: 'Release Risk',
    persona: 'RA / QA / anyone signed in',
    purpose:
      'Every label variant ranked before release by a transparent points score: open obligations, unknowns, unapproved wording, rule and source changes, look-alike sibling packs and verifier findings, with every reason listed. Rule-based triage, not machine learning and not a probability; never a gate.',
    state: 'BUILT',
    phase: 'Case study approach #8',
  },
  {
    id: 'wording',
    requirement: 'FR-64 (ADR-034)',
    title: 'Wording Assistant',
    persona: 'Engineer / RA',
    purpose:
      'AI drafts a phrase wording or translation grounded on the saved clause its rules cite; fixed checks reject claims, invented quotes and untranslated text. A person adopts it as a DRAFT that blocks labels; a different RA approves the exact text. AI never approves or releases.',
    state: 'BUILT',
    phase: 'Case study approach #1',
  },
  {
    id: 'ai',
    requirement: 'FR-61…63 (P1)',
    title: 'AI Obligation Lab',
    persona: 'RA / engineer (research demo)',
    purpose:
      'Evidence-linked candidate obligations from curated sources, challenged by contrastive and metamorphic test cases before any human review. Never activates a rule.',
    state: 'BUILT',
    phase: 'Phase 6',
  },
  {
    id: 'benchmarks',
    requirement: 'FR-75 (P1)',
    title: 'Benchmark Dashboard',
    persona: 'Judge',
    purpose:
      'Every committed benchmark run with its kind (pre-registered, rerun, post-hoc, dev self-test), raw x/n, baselines, ablations, intervals and a live manifest check.',
    state: 'BUILT',
    phase: 'After Phase 9',
  },
  {
    id: 'line',
    requirement: 'Stage 17 (P2, simulated)',
    title: 'Line Check',
    persona: 'Planner + line operator',
    purpose:
      'SIMULATED line-side scan, not line clearance: a work order pins the released revision in effect on its date; the operator scans a pack and it is accepted or held, with every scan in the audit trail.',
    state: 'BUILT',
    phase: 'Review fix 7',
  },
]
