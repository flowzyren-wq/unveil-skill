#!/usr/bin/env python3
"""Independent verifier for a web_re_intake output tree.

Re-hashes recorded evidence files, re-parses captured source with the real
parser, recomputes counts from disk (never trusts intake stdout), optionally
runs node --check on emitted inline JS, and writes verification.json.
Exit 0 = PASS, 1 = FAIL. No network. No input modification.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from web_re_intake import analyze, VER


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True)
    p.add_argument("--check-inputs", action="store_true",
                   help="verify hashes.json rows against disk")
    p.add_argument("--run-node", action="store_true",
                   help="run node --check on every emitted inline JS file")
    args = p.parse_args()

    out = Path(args.out).resolve()
    checks: dict[str, bool | str] = {}
    src = out / "evidence/source.html"
    analysis_path = out / "evidence/analysis.json"

    checks["evidence/source.html exists"] = src.is_file()
    checks["evidence/analysis.json exists"] = analysis_path.is_file()
    if not (checks["evidence/source.html exists"] and checks["evidence/analysis.json exists"]):
        finish(out, checks)
        return

    raw = src.read_bytes()
    analysis = json.loads(analysis_path.read_text(encoding="utf-8"))
    hashes = json.loads((out / "evidence/hashes.json").read_text())
    canonical = json.dumps(analysis, sort_keys=True, ensure_ascii=False).encode()

    mf = out / "MANIFEST.json"
    checks["analysis_sha256 matches MANIFEST"] = (
        mf.is_file() and json.loads(mf.read_text()).get("analysis_sha256") == sha256_bytes(canonical))

    # Re-parse with the exact same real parser, from disk. Counts must agree.
    reparsed = analyze(raw.decode("utf-8", errors="replace"),
                       json.loads(mf.read_text()).get("base_url", "") if mf.is_file() else "")
    keys = ("tag_counts", "ids", "inline_scripts", "inline_styles", "forms", "endpoints_observed")
    mismatches = [k for k in keys if reparsed.get(k) != analysis.get(k)]
    checks["re-parse counts match analysis"] = not mismatches
    if mismatches:
        checks["re-parse mismatch keys"] = ", ".join(mismatches)

    if args.check_inputs:
        bad = []
        for row in hashes:
            f = Path(row["path"])
            if not f.is_file() or sha256_bytes(f.read_bytes()) != row["sha256"]:
                bad.append(row["path"])
        checks[f"inputs unchanged ({len(hashes) - len(bad)}/{len(hashes)})"] = not bad
        if bad:
            checks["changed inputs"] = ", ".join(bad[:5])

    copied = [r for r in hashes if r.get("copied_to", "").startswith("reconstructed/assets/")]
    bad_copy = [r["copied_to"] for r in copied
                if not (out / r["copied_to"]).is_file()
                or sha256_bytes((out / r["copied_to"]).read_bytes()) != r["sha256"]]
    checks[f"copied assets ({len(copied) - len(bad_copy)}/{len(copied)})"] = not bad_copy

    cov_path = out / "evidence/coverage.json"
    if cov_path.is_file():
        cov = json.loads(cov_path.read_text())
        expected = ("FULL" if cov["coverage_percent"] >= 80
                    and all(v >= 0.5 for v in cov["ratios"].values()) else "PARTIAL")
        checks["coverage gate recomputed"] = expected == cov["gate"]

    if args.run_node:
        inline = sorted((out / "reconstructed/src/inline").glob("*.js"))
        results = []
        for f in inline:
            r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            results.append((f.name, r.returncode, (r.stderr or r.stdout).strip()))
        (out / "tests/node-check.log").write_text(
            "\n".join(f"{n}: rc={rc} {msg}" for n, rc, msg in results) or "# no inline JS\n",
            encoding="utf-8")
        passed = sum(1 for _, rc, _ in results if rc == 0)
        checks[f"node --check ({passed}/{len(results)})"] = all(rc == 0 for _, rc, _ in results)

    finish(out, checks)


def finish(out: Path, checks: dict) -> None:
    ok = all(v is True for k, v in checks.items() if isinstance(v, bool))
    out.mkdir(parents=True, exist_ok=True)
    (out / "verification.json").write_text(json.dumps(
        {"verified_with": VER, "checks": checks, "result": "PASS" if ok else "FAIL"},
        indent=2), encoding="utf-8")
    for k, v in checks.items():
        print(f"[{'PASS' if v is True else 'FAIL'}] {k}" + (f" -> {v}" if isinstance(v, str) else ""))
    print("RESULT:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
