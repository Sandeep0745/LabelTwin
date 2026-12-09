// Every view in the navigation, with the requirement it serves. Each stays PLANNED until real
// code backs it. The four P0 views (FR-70…FR-73) are BUILT as of Phase 4.
export type BuildState = 'BUILT' | 'PLANNED'
export type Group = 'Create' | 'Check' | 'Release' | 'Watch and prove'
// The order of the menu. Agent Run has no group: it stands on top, under Mission Control.
export const GROUPS: Group[] = ['Create', 'Check', 'Release', 'Watch and prove']

export interface ViewDef {
  id: string
  group: Group | null
  requirement: string
  title: string
  persona: string
  purpose: string
  state: BuildState
  phase: string
}

export const VIEWS: ViewDef[] = [
  {
    id: 'agents',
    group: null,
    requirement: 'FR-76 (ADR-045)',
    title: 'Agent Run',
    persona: 'Label engineer; RA / QA follow it',
    purpose:
      'One request goes through impact, writer, designer, checker and audit, each with its input, output and result. The order is fixed, and it stops for a person: wording approval, the change, the layout, then RA and QA. No agent can sign or release.',
    state: 'BUILT',
    phase: 'Case study approach #7',
  },
  {
    id: 'impact',
    group: 'Create',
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
    group: 'Create',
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
    group: 'Check',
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
    group: 'Release',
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
    group: 'Check',
    requirement: 'FR-45, FR-79 (ADR-029, ADR-049)',
    title: 'Compliance Check',
    persona: 'Anyone signed in',
    purpose:
      'Upload a label as PDF, picture or photo and pick its variant: each required element is looked for and marked, the GS1 barcode is decoded, and anything unreadable goes to review. Advisory, rule-based, audited.',
    state: 'BUILT',
    phase: 'Case study approach #2',
  },
  {
    id: 'compare',
    group: 'Check',
    requirement: 'FR-46, FR-79 (ADR-030, ADR-049)',
    title: 'Artwork Compare',
    persona: 'Anyone signed in',
    purpose:
      'Upload revised artwork (PDF, picture or photo) and compare it with the approved version (an upload or a released revision): text changes, barcode changes, layout shifts and graphic changes, highlighted on both pages. Descriptive, advisory, audited.',
    state: 'BUILT',
    phase: 'Case study approach #4',
  },
  {
    id: 'translations',
    group: 'Check',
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
    group: 'Watch and prove',
    requirement: 'FR-48, FR-77 (ADR-032, ADR-046)',
    title: 'Regulation Watch',
    persona: 'RA / anyone signed in',
    purpose:
      'A timer compares the official text the rules cite (eCFR, EU MDR) with the newest version while the app runs; a changed clause raises an alert naming the rules and labels it affects, and an RA acknowledges it. Also on request. Advisory, audited; changes no rule.',
    state: 'BUILT',
    phase: 'Case study approach #5',
  },
  {
    id: 'forecast',
    group: 'Watch and prove',
    requirement: 'FR-80 (ADR-050)',
    title: 'Change Forecast',
    persona: 'RA / product owner / anyone signed in',
    purpose:
      'Every reviewed rule that is not in effect yet, every rule of today with another text, and every listed product change, tried on every label in effect: a heatmap shows which labels would fail and why. Rule-based, not machine learning and not a probability; changes and records nothing.',
    state: 'BUILT',
    phase: 'Case study approach #8',
  },
  {
    id: 'risk',
    group: 'Release',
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
    group: 'Create',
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
    group: 'Watch and prove',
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
    group: 'Watch and prove',
    requirement: 'FR-75 (P1)',
    title: 'Benchmark Dashboard',
    persona: 'Judge',
    purpose:
      'Every committed benchmark run with its kind (pre-registered, rerun, post-hoc, dev self-test), raw x/n, baselines, ablations, intervals and a live manifest check.',
    state: 'BUILT',
    phase: 'After Phase 9',
  },
  {
    id: 'scan',
    group: 'Release',
    requirement: 'FR-78 · Case study approach #9 (ADR-048)',
    title: 'Live Scanner',
    persona: 'Line operator / anyone signed in',
    purpose:
      'Hold a printed label in front of the camera: the barcode is read, every text and symbol is compared with the approved artwork, and each part is marked green or red in the picture, with guided steps. Fixed rules, no AI. Nothing is recorded; not line clearance.',
    state: 'BUILT',
    phase: 'Case study approach #9',
  },
  {
    id: 'line',
    group: 'Release',
    requirement: 'Stage 17 (P2, simulated)',
    title: 'Line Check',
    persona: 'Planner + line operator',
    purpose:
      'SIMULATED line-side scan, not line clearance: a work order pins the released revision in effect on its date; the operator scans a pack and it is accepted or held, with every scan in the audit trail.',
    state: 'BUILT',
    phase: 'Review fix 7',
  },
]
