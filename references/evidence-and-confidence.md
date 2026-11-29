# Evidence & Confidence System

## Classification (use verbatim)

- VERIFIED — direct artifact, checked by tool output.
- HIGH CONFIDENCE — multiple independent strong signals agree.
- MEDIUM CONFIDENCE — supporting evidence, not fully confirmed.
- LOW CONFIDENCE — hypothesis with weak support.
- UNKNOWN — not determinable with current access.
- UNAVAILABLE — cannot be obtained with available methods/access.

## Evidence Ledger (one row per finding)

| Finding | Classification | Artifact (path/log/screenshot/HAR) | Fact / Analysis / Hypothesis | Impact if wrong |
|---|---|---|---|---|
| ... | ... | ... | ... | ... |

Rules:
- No conclusion without an artifact pointer. "It looks like X" is not evidence.
- Separate fact (observed), analysis (inferred from observed), hypothesis (untested).
- If an assumption is unavoidable, record it and its impact on reconstruction in the last column.
- Never raise confidence because an implementation looks convincing.

## Per-Component Confidence Matrix

Components to rate: Architecture, Technology stack, Features, UI, Logic, API, Database, Dependencies, Reconstructed source.

| Component | Classification | Basis |
|---|---|---|
| ... | ... | ... |

## Report Skeleton (all nine sections mandatory)

A. Target Overview — name, type, format, detected tech, complexity, analysis status.
B. Architecture Map — component relationships (use `graphify` if a large codebase was analyzed).
C. Findings — evidence ledger, grouped by layer.
D. Feature Breakdown — feature / behavior / reconstruction status.
E. Reconstruction Plan — stack, structure, strategy, category separation (original / recovered / reconstructed / estimated / unknown).
F. Reconstructed Source Code — organized project tree + key files (not scattered snippets).
G. Validation Report — build status, test results, compatibility, comparison method.
H. Limitations — components not understood/reconstructed/verified and why.
I. Confidence Report — the per-component matrix above.
