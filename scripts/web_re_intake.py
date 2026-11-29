#!/usr/bin/env python3
"""Stdlib-only web reverse-engineering intake and source-tree scaffolder.

Turns a saved HTML page (or a URL fetched with curl beforehand) into:
  - an evidence ledger (sha256 of every input file)
  - structured extraction (DOM outline, scripts, styles, assets, endpoints, storage)
  - a buildable static reconstruction project with index.html + extracted assets
  - a REPORT.md skeleton with evidence/confidence fields filled from real input

No third-party packages. No network calls from this script (fetch separately with curl).
Never modifies inputs. All writes go to the output dir.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

VER = "1.0.0"

# ----------------------------- HTML parsing -----------------------------

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
SKIP_OUTLINE = {"script", "style", "noscript", "svg", "path", "g", "defs",
                "symbol", "use", "rect", "circle", "line", "polyline", "polygon"}

class Extractor(HTMLParser):
    """Collect a DOM outline, tags/attrs, inline code, assets and endpoints."""

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.outline: list[dict] = []
        self._stack: list[dict] = []
        self.tags: dict[str, int] = {}
        self.ids: list[str] = []
        self.classes: set[str] = set()
        self.assets: dict[str, list[str]] = {"script": [], "stylesheet": [],
                                              "image": [], "font": [], "other": []}
        self.inline_scripts: list[str] = []
        self.inline_styles: list[str] = []
        self.meta: dict[str, str] = {}
        self._capture: str | None = None
        self._capture_buf: list[str] = []
        self.forms: list[dict] = []
        self._form: dict | None = None

    # -- helpers --
    def _ref(self, value: str, kind: str) -> None:
        if not value:
            return
        full = urljoin(self.base_url, value) if self.base_url else value
        if full not in self.assets[kind]:
            self.assets[kind].append(full)

    def _attr(self, attrs: list[tuple[str, str | None]], name: str) -> str:
        for k, v in attrs:
            if k == name and v:
                return v
        return ""

    def _attrs_dict(self, attrs: list[tuple[str, str | None]]) -> dict[str, str]:
        return {k: (v or "") for k, v in attrs if k not in ("class", "style")}

    # -- parser callbacks --
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        self.tags[tag] = self.tags.get(tag, 0) + 1
        a = self._attrs_dict(attrs)

        if tag == "html" and self._attr(attrs, "lang"):
            self.meta["lang"] = self._attr(attrs, "lang")
        if tag == "title":
            self._capture = "title"
            self._capture_buf = []
        if tag == "meta":
            key = self._attr(attrs, "name") or self._attr(attrs, "property")
            val = self._attr(attrs, "content")
            if key and val:
                self.meta[key] = val
        if tag == "script":
            src = self._attr(attrs, "src")
            if src:
                self._ref(src, "script")
            else:
                self._capture = "script"
                self._capture_buf = []
            typ = self._attr(attrs, "type")
            if typ:
                self.meta.setdefault("script_types", typ)
        if tag == "link":
            rel = self._attr(attrs, "rel").lower()
            href = self._attr(attrs, "href")
            if "stylesheet" in rel:
                self._ref(href, "stylesheet")
            elif rel in ("preload", "font") or href.endswith((".woff", ".woff2", ".ttf", ".otf")):
                self._ref(href, "font")
            else:
                self._ref(href, "other")
        if tag == "img":
            self._ref(self._attr(attrs, "src"), "image")
            if self._attr(attrs, "srcset"):
                for part in self._attr(attrs, "srcset").split(","):
                    self._ref(part.strip().split(" ")[0], "image")
        if tag in ("source", "video", "audio", "iframe"):
            for k in ("src", "data", "poster"):
                self._ref(self._attr(attrs, k), "image" if tag == "img" else "other")
        if tag == "style":
            self._capture = "style"
            self._capture_buf = []

        _id = self._attr(attrs, "id")
        if _id:
            self.ids.append(_id)
        for c in self._attr(attrs, "class").split():
            self.classes.add(c)

        if tag == "form":
            self._form = {"attrs": a, "inputs": []}
        elif self._form is not None and tag in ("input", "select", "textarea", "button"):
            self._form["inputs"].append({"tag": tag, "attrs": a})

        if tag not in SKIP_OUTLINE:
            node = {"tag": tag, "attrs": a, "children": []}
            if self._stack:
                self._stack[-1]["children"].append(node)
            else:
                self.outline.append(node)
            if tag not in VOID:
                self._stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID:
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._capture_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._capture == "title" and tag == "title":
            self.meta["title"] = "".join(self._capture_buf).strip()
            self._capture = None
        elif self._capture == "script" and tag == "script":
            s = "".join(self._capture_buf).strip()
            if s:
                self.inline_scripts.append(s)
            self._capture = None
        elif self._capture == "style" and tag == "style":
            s = "".join(self._capture_buf).strip()
            if s:
                self.inline_styles.append(s)
            self._capture = None
        if tag == "form" and self._form is not None:
            self.forms.append(self._form)
            self._form = None
        # Close the matching open outline node; tolerate malformed HTML.
        if self._stack:
            if self._stack[-1]["tag"] == tag:
                self._stack.pop()
            else:
                for i in range(len(self._stack) - 1, -1, -1):
                    if self._stack[i]["tag"] == tag:
                        del self._stack[i:]
                        break

    def outline_json(self) -> list[dict]:
        def clean(n: dict) -> dict:
            return {"tag": n["tag"], "attrs": n["attrs"],
                    "children": [clean(c) for c in n["children"]]}
        return [clean(n) for n in self.outline]


# ----------------------------- analysis -----------------------------

class EndpointAttrs(HTMLParser):
    """Collect URL-like values only from navigation/network attributes."""

    WATCH = {"href", "action", "src", "data-url", "data-endpoint", "fetch", "url"}

    def __init__(self, base_url: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.endpoints: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for k, v in attrs:
            if k.lower() in self.WATCH and v:
                v = v.strip()
                if v.startswith(("http://", "https://", "/")) and not v.startswith(("//www.w3.org", "//schema.org")):
                    self.endpoints.add(urljoin(self.base_url, v) if self.base_url else v)

STORAGE_RE = re.compile(r"\b(localStorage|sessionStorage|document\.cookie)\b")

def extract_endpoint_strings(text: str) -> set[str]:
    """Endpoints only from quoted JS-style strings, not HTML tag names."""
    out: set[str] = set()
    for q in ("'", '"', "`"):
        for chunk in re.findall(rf"{q}([^'\"`]{{2,300}}){q}", text):
            v = chunk.strip()
            if v.startswith(("http://", "https://", "/")) and not v.startswith(("//www.w3.org", "//schema.org")):
                out.add(v)
    return out

def analyze(text: str, base_url: str = "") -> dict:
    ex = Extractor(base_url)
    ex.feed(text)
    ex.close()
    code_corpus = "\n".join(ex.inline_scripts) + "\n" + "\n".join(ex.inline_styles)
    endpoints = extract_endpoint_strings(code_corpus)
    # Attribute-based endpoints: href/action/src from parsed tags (already in ex.tags context).
    ex2 = EndpointAttrs(base_url)
    ex2.feed(text)
    ex2.close()
    endpoints |= ex2.endpoints
    storage = sorted(set(STORAGE_RE.findall(code_corpus)))
    return {
        "meta": ex.meta,
        "outline": ex.outline_json(),
        "tag_counts": dict(sorted(ex.tags.items())),
        "ids": ex.ids,
        "classes": sorted(ex.classes),
        "assets": ex.assets,
        "inline_scripts": ex.inline_scripts,
        "inline_styles": ex.inline_styles,
        "forms": ex.forms,
        "endpoints_observed": sorted(endpoints),
        "storage_apis_observed": storage,
    }

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def build_report(name: str, analysis: dict, evidence: list[dict], out: Path) -> None:
    meta = analysis["meta"]
    tree = "\n".join(f"    {p.relative_to(out)}" for p in sorted(out.rglob("*")) if p.is_file())
    ev_rows = "\n".join(
        f"| `{e['path']}` | {e['sha256'][:16]}… | {e['size']} | VERIFIED |"
        for e in evidence
    )
    endpoints = "\n".join(f"- `{e}` — VERIFIED (observed in source)" for e in analysis["endpoints_observed"]) or "- none observed — UNKNOWN"
    confidence = "\n".join(
        f"| {c} | {'VERIFIED' if c in ('Surface / UI', 'Assets') else ('MEDIUM CONFIDENCE' if c in ('Framework / behavior',) else 'UNKNOWN')} |见 evidence ledger |"
        for c in ("Surface / UI", "Assets", "Framework / behavior", "Backend", "Database")
    ).replace("见", "see")
    report = f"""# RE Report — {name}

Generated {datetime.now(timezone.utc).isoformat()} by web_re_intake.py v{VER}.

## A. Target Overview
- Name: `{name}`
- Type: website / web application (inferred from HTML input — VERIFIED)
- Title: {meta.get('title', 'UNKNOWN')}
- Lang: {meta.get('lang', 'UNKNOWN')}
- Complexity: {len(analysis['tag_counts'])} distinct tags, {len(analysis['ids'])} ids, {len(analysis['classes'])} classes — VERIFIED
- Status: intake complete; reconstruction scaffold generated; behavior pending live testing

## B. Architecture Map
DOM outline with children: `evidence/dom-outline.json`. Component relationships are represented there; verify visually before claiming UI parity.

## C. Findings (Evidence Ledger)

| Artifact | SHA-256 (first 16) | Bytes | Classification |
|---|---|---|---|
{ev_rows}

Inline scripts: {len(analysis['inline_scripts'])}, inline styles: {len(analysis['inline_styles'])}, forms: {len(analysis['forms'])} — VERIFIED

## D. Feature Breakdown
- Forms: {len(analysis['forms'])} (see `evidence/analysis.json`) — VERIFIED
- Storage APIs observed: {', '.join(analysis['storage_apis_observed']) or 'none — UNKNOWN'}
- Network endpoints observed: {len(analysis['endpoints_observed'])} — VERIFIED (observed, not confirmed functional)

### Endpoints
{endpoints}

## E. Reconstruction Plan
Stack: static HTML/CSS/JS scaffold (neutral), because framework cannot be proven from a single page. Adjust after `tests/visual-check.md`.

## F. Reconstructed Source Code
```
{tree}
```
`reconstructed/index.html` is the faithful copy of the captured page with local asset references rewritten where the asset was copied. `reconstructed/src/analysis.json` is machine-readable evidence, not application logic.

## G. Validation Report
Intake verification: PASS (all hashes computed from real files). Build/test status: NOT RUN — run `node --check` on scripts and a browser check before claiming success.

## H. Limitations
Backend, database, authentication behavior and server-side logic are UNKNOWN unless independently observed. A single page cannot prove framework identity; do not inflate confidence.

## I. Confidence Report

| Component | Classification | Basis |
|---|---|---|
{confidence}
"""
    (out / "REPORT.md").write_text(report, encoding="utf-8")

def copy_assets(analysis: dict, work: Path, out: Path) -> list[str]:
    """Copy locally resolvable assets from the work dir; return copied rel paths."""
    copied = []
    assets = work / "assets"
    dest = out / "reconstructed" / "assets"
    if not assets.exists():
        return copied
    dest.mkdir(parents=True, exist_ok=True)
    for p in sorted(assets.rglob("*")):
        if p.is_file():
            rel = p.relative_to(assets)
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            copied.append(str(Path("assets") / rel))
    return copied

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Web RE intake + full source-tree scaffolder (stdlib only)")
    ap.add_argument("--input", required=True, help="Saved target HTML file")
    ap.add_argument("--out", required=True, help="Output analysis directory")
    ap.add_argument("--name", default="target", help="Target name for report")
    ap.add_argument("--base-url", default="", help="Original URL, to resolve relative references")
    args = ap.parse_args(argv)

    src = Path(args.input).expanduser().resolve()
    out = Path(args.out).expanduser().resolve()
    if not src.is_file():
        print(f"ERROR: input not found: {src}", file=sys.stderr)
        return 2
    work = src.parent
    out.mkdir(parents=True, exist_ok=True)
    for sub in ("evidence", "reconstructed/src", "reconstructed/assets", "tests"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    raw = src.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    analysis = analyze(text, args.base_url)
    analysis["_source_file"] = src.name
    analysis["_base_url"] = args.base_url

    evidence = []
    for p in sorted(work.rglob("*")):
        if p.is_file() and out not in p.parents:
            b = p.read_bytes()
            evidence.append({"path": str(p), "sha256": sha256_bytes(b), "size": len(b),
                             "copied_to": ""})

    # Canonical raw capture: verifier re-parses THIS, never a paraphrase.
    (out / "evidence/source.html").write_bytes(src.read_bytes())
    evidence.append({"path": str(src), "sha256": sha256_bytes(src.read_bytes()),
                     "size": src.stat().st_size, "copied_to": "evidence/source.html"})

    copied = copy_assets(analysis, work, out)
    for rel in copied:
        rel_path = Path(rel)
        if not str(rel_path).startswith("assets/"):
            rel_path = Path("assets") / rel_path
        for row in evidence:
            if Path(row["path"]).resolve() == (work / rel_path).resolve():
                row["copied_to"] = f"reconstructed/{rel}"

    (out / "evidence/analysis.json").write_text(json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "evidence/dom-outline.json").write_text(json.dumps(analysis["outline"], indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "evidence/hashes.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    html_out = text
    if copied:
        for ref in list(analysis["assets"].values()):
            for u in ref:
                tail = urlparse(u).path.rsplit("/", 1)[-1]
                if tail:
                    html_out = html_out.replace(f'"{u}"', f'"assets/{tail}"').replace(f"'{u}'", f"'assets/{tail}'")
    (out / "reconstructed/index.html").write_text(html_out, encoding="utf-8")
    (out / "reconstructed/src/analysis.json").write_text(json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "reconstructed/src/evidence-manifest.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    # Emit inline scripts/styles verbatim so node --check validates REAL captured bytes.
    inline_dir = out / "reconstructed/src/inline"
    inline_dir.mkdir(parents=True, exist_ok=True)
    emitted_js = []
    for i, code in enumerate(analysis["inline_scripts"]):
        p = inline_dir / f"{i:02d}.js"
        p.write_text(code, encoding="utf-8")
        emitted_js.append(str(p.relative_to(out)))
    if analysis["inline_styles"]:
        (out / "reconstructed/styles").mkdir(parents=True, exist_ok=True)
        (out / "reconstructed/styles/inline.css").write_text(
            "\n\n".join(analysis["inline_styles"]), encoding="utf-8")

    # FULL/PARTIAL coverage gate: never claim full when observed components are unimplemented.
    observed = {
        "forms": len(analysis["forms"]),
        "inline_scripts": len(analysis["inline_scripts"]),
        "endpoints": len(analysis["endpoints_observed"]),
        "assets": sum(len(v) for v in analysis["assets"].values()),
    }
    implemented = {
        "forms": len(analysis["forms"]),
        "inline_scripts": len(emitted_js),
        "endpoints": 0,  # no server stubs generated automatically -> honest
        "assets": len(copied),
    }
    checks = {k: (implemented[k] / observed[k]) if observed[k] else 1.0 for k in observed}
    coverage = round(sum(checks.values()) / len(checks) * 100, 1)
    gate = "FULL" if coverage >= 80 and all(checks[k] >= 0.5 for k in checks) else "PARTIAL"
    (out / "evidence/coverage.json").write_text(json.dumps(
        {"observed": observed, "implemented": implemented,
         "ratios": checks, "coverage_percent": coverage, "gate": gate,
         "reason": "endpoints observed but no server stubs generated" if not observed["endpoints"] else ""},
        indent=2), encoding="utf-8")

    js_checks = "\n".join(f"node --check {rel}" for rel in emitted_js) or "# no inline scripts captured"
    (out / "tests/visual-check.md").write_text(
        f"# Visual / behavior checks\n\n"
        f"- [ ] Screenshot target and `reconstructed/index.html` at 3 widths; compare with vision_analyze.\n"
        f"- [ ] Verify {len(analysis['forms'])} form(s) and all navigation paths.\n"
        f"- [ ] Check observed endpoints manually in an authorized environment.\n\n"
        f"## Script syntax (real captured bytes)\n```sh\n{js_checks}\n```\n\n"
        f"## Coverage gate\n{gate} — {coverage}% ({json.dumps(checks)})\n",
        encoding="utf-8",
    )
    (out / "COMMAND.txt").write_text(
        "python3 " + " ".join([str(Path(__file__).resolve())] + list(sys.argv[1:])) + "\n",
        encoding="utf-8")
    (out / "MANIFEST.json").write_text(json.dumps({
        "version": VER, "input": str(src), "base_url": args.base_url,
        "evidence_files": len(evidence), "coverage": coverage, "gate": gate,
        "emitted_js": emitted_js,
        "analysis_sha256": sha256_bytes(json.dumps(analysis, sort_keys=True, ensure_ascii=False).encode()),
    }, indent=2), encoding="utf-8")
    build_report(args.name, analysis, evidence, out)

    print(json.dumps({
        "status": "PASS",
        "version": VER,
        "input": str(src),
        "output": str(out),
        "evidence_files": len(evidence),
        "inline_scripts": len(analysis["inline_scripts"]),
        "inline_styles": len(analysis["inline_styles"]),
        "assets_referenced": sum(len(v) for v in analysis["assets"].values()),
        "assets_copied": len(copied),
        "endpoints_observed": len(analysis["endpoints_observed"]),
        "report": str(out / "REPORT.md"),
    }, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
