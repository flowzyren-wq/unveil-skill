# Target Playbooks

Each target type needs its own tools and order. Check tool availability with `terminal(command="command -v <tool> || echo MISSING")` before using it. When a tool is missing, state why it was needed and use the listed alternative. Never fabricate an analysis step.

## Tool Selection Policy

Select by target and task, never one method for all: file inspection (`read_file`, `search_files`), binary analysis (`file`, `xxd`, `strings`), decompilation (jadx/apktool/class-dump/Ghidra), static analysis, dynamic analysis (Frida/Objection), debugging, network inspection (HAR/curl logs), UI inspection (`browser_navigate`, `vision_analyze`), screenshot comparison, asset extraction, DB inspection, dependency analysis, documentation research (`web_search`/`web_extract`), build and testing. Name the concrete tool in the evidence ledger for every finding. If a needed tool is absent, record it in Limitations with the reason and the alternative used.

## Websites / Web Apps

- Surface: `browser_navigate` to the live target, `vision_analyze` on screenshots for layout/colors/typography/responsive breakpoints.
- Structure: save page source via `terminal(command="curl -sL <url> -o page.html")`; parse DOM hierarchy, CSS, script tags, framework signatures (React/Vue/Next markers), routes.
- Behavior: browser interactions, form handling, state transitions, error/loading/empty states; capture network via HAR or devtools; document public API endpoints actually observed.
- Storage: cookies, localStorage, sessionStorage, session behavior from browser observation only.
- Reconstruct: HTML/CSS/JS project with same component hierarchy, routing, and interactions. Mark backend UNKNOWN unless endpoints were observed.
- Alternative if browser unavailable: static HTML/JS analysis + documented behavior; label surface confidence LOW.

### UI/UX reconstruction checklist

Examine and document each item with a screenshot or CSS artifact before rebuilding: layout, spacing, dimensions, color palette (exact hex), typography, font weights, icons, shapes, shadows, borders, animations, transitions, navigation patterns, responsive breakpoints, dark/light mode, interaction feedback, loading states, empty states, error states. Use `vision_analyze` on screenshots and extracted assets as the reference of record. Do not substitute free interpretation when a more accurate reference (screenshot, asset, computed style) exists. Compare each rebuilt state against the target in Phase 9 and log mismatches.

## Android APK

- Inventory: `aapt2 dump badging`, `unzip -l`, manifest via apktool.
- Static: apktool decode (resources/manifest/smali), jadx decompile (Java), `strings` for URLs/keys/endpoints; graphify for module map.
- Dynamic (authorized test env only): emulator + Frida/Objection for runtime behavior, SQLite/SharedPreferences inspection.
- Reconstruct: based on evidence tier — original source if found, recovered bytecode/decompiled source if decoded, reconstructed implementation for observed behavior. See `mobile-app-penetration-testing` for detailed Frida/MITM procedures.
- Note: obfuscation (R8/ProGuard), native libs, and attestation checks reduce confidence; tag UNAVAILABLE where blocked.

## iOS IPA

- Inventory: `unzip -l`, `Info.plist`, Mach-O binary. Static: `class-dump` headers, `strings`, Ghidra/Hopper for disassembly if available.
- Dynamic requires jailbroken test device; else label runtime UNAVAILABLE and rely on static + documented behavior.
- Reconstruct from observed UI/assets/headers; never claim Swift source recovery from headers alone — that is reconstructed.

## Desktop Native / Cross-platform

- Inventory: file type (`file`), linked libs (`ldd`/`otool`), strings, symbols, package/installer metadata.
- Static: disassembly/decompilation with Ghidra/radare2/IDA if available; config/resource extraction.
- Cross-platform frameworks (Electron, Flutter, Qt): identify framework signature first, then use the matching asset format (JS bundles, Dart snapshot, qrc) — do not treat them as native binaries.
- Reconstruct: same language/framework when evidence supports it; else choose closest and document divergence.

## APIs / Backends

- Observe only authorized endpoints: request/response capture (HAR, curl logs), auth flow, headers, status codes, error shapes, pagination, rate limits.
- Schema inference from observed responses only; mark unobserved fields UNKNOWN. Do not guess hidden endpoints.
- Reconstruct: server project with matching routes, data models, validation, and error handling; document inferred vs verified behavior.

## Databases / Data Files

- Inspect schema and sample data read-only: `sqlite3 <db> .schema`, `.tables`, `SELECT` on non-sensitive rows only.
- No credential/private-data extraction. If a table contains secrets, record its existence and stop.
- Reconstruct: schema + seed data (sanitized) + query layer from observed usage.

## Binary/Unknown Formats

- `file`, `xxd` header, `strings`, entropy check; identify magic bytes against known formats.
- If format is proprietary and undocumented, mark UNKNOWN and reconstruct only the observable interface.
