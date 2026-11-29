# Reconstruction & QA Templates

## Reconstruction Plan Template

```
TARGET: <name>
GOAL: <what working reimplementation must do>
CATEGORIES:
  1. Original source found: <paths or NONE>
  2. Recovered/decompiled source: <paths or NONE>
  3. Reconstructed implementation: <scope>
  4. Estimated implementation: <scope + assumption + impact>
  5. Unknown / not built: <scope + reason>
STACK: <language/framework and why evidence supports it>
STRUCTURE:
  reconstructed/
    src/...
    tests/...
    config...
    BUILD.md
OUT OF SCOPE: <intentional exclusions>
```

## Validation Matrix

| Check | Command / Method | Result (real output) | Status |
|---|---|---|---|
| Build | `terminal(command="...")` | exit 0 / errors | PASS/FAIL |
| Syntax | `terminal(command="...")` | ... | ... |
| Unit tests | test runner | N passed, N failed | ... |
| Integration | test runner | ... | ... |
| UI / visual | `vision_analyze` screenshot diff | ... | ... |
| Navigation | scripted clicks / routes | ... | ... |
| Error handling | injected bad input | ... | ... |
| Differential vs target | side-by-side comparison | mismatch list | ... |

## Mismatch List Format

| # | Mismatch | Severity | Evidence (target vs reconstruction) | Fix status |
|---|---|---|---|---|
| ... | ... | ... | ... | ... |

Rules:
- Every mismatch gets evidence from both sides; no vague "looks different".
- Fix one mismatch, re-run build + tests + differential, then mark fix status.
- If 3+ fixes fail on the same symptom, stop and question architecture (`systematic-debugging`).
- Finish only when remaining mismatches are justified by unavailable evidence — never by skipped work.
