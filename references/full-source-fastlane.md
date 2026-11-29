# Full-Source Fast Lane

Use this when the user says "langsung jadi source code full" / wants a runnable project, not just analysis. It does NOT skip evidence: the scaffold is generated from real input files, and unproven behavior stays tagged UNKNOWN.

## Golden Rule

Produce a **buildable directory**, not a chat full of snippets. Every phase writes files into `re-<target>/`. The final answer points to `reconstructed/` and `REPORT.md`, with real command output proving build/test status.

## 0. Setup (once per target)

```sh
export RE_SKILL=<SKILL_DIR>
mkdir -p "$TMPDIR/re-<target>"
cd "$TMPDIR/re-<target>"
sha256sum <original target file> > evidence/original.sha256   # before any analysis
```

Never modify the original. Archive backups to `bak/`, never delete.

## 1. Web Target — Automated Intake (preferred first step)

Fetch the page **with its assets** into a work dir, then run the scaffolder:

```sh
mkdir -p work/assets
curl -sSL --compressed -A 'Mozilla/5.0' 'https://TARGET/' -o work/index.html
# extract asset URLs from HTML, then fetch each into work/assets/ with curl
python3 "$RE_SKILL/scripts/web_re_intake.py" \
  --input work/index.html --out out --name TARGET --base-url 'https://TARGET/'
```

Output tree (generated, verified in a real run):

```
out/
  REPORT.md                       # 9 sections, evidence ledger, confidence
  evidence/analysis.json          # DOM, tags, ids, classes, forms, scripts, endpoints
  evidence/dom-outline.json       # nested DOM tree
  evidence/hashes.json            # sha256 of every input file
  reconstructed/index.html        # faithful page copy, local asset refs rewritten
  reconstructed/assets/...        # copied real assets
  reconstructed/src/analysis.json
  reconstructed/src/evidence-manifest.json
  tests/visual-check.md           # concrete checks + node --check commands
```

The script is stdlib-only (Python 3.14+), makes no network calls, never writes into the input dir, and prints a JSON summary. If `status` isn't `PASS`, stop and fix the cause — do not hand-write a fake tree.

## 2. Web Target — Complete the Source Manually After Intake

Intake gives surface + structure. Before claiming "full source":

1. Read `evidence/analysis.json`; identify framework signals (React/Vue/Next markers in scripts, `__NEXT_DATA__`, `data-reactroot`, etc.) and record confidence.
2. Convert the faithful `index.html` into a component layout only when component boundaries are evidenced. Otherwise keep it as a static faithful implementation and say so.
3. Recreate each observed endpoint as a local stub (e.g. `src/api/<name>.js` or a small server) from the **observed** request/response shape only. Tag unobserved fields UNKNOWN.
4. Implement observed storage usage and form handling; tag server-dependent flows UNAVAILABLE if no authorized server access.
5. Run the checks in `tests/visual-check.md`; fill real results into REPORT.md sections G and I.

## 3. App / APK Target — Toward Full Android Source Tree

Tool reality on this host (checked): reference host only; verify tools on your own machine.

```sh
export AAPT2=<ANDROID_SDK>/build-tools/36.0.0/aapt2
java -jar <TOOLS_DIR>/apktool.jar d target.apk -o work/apk-decoded
$AAPT2 dump badging target.apk > evidence/badging.txt
unzip -l target.apk > evidence/zip-list.txt
strings -a target.apk > evidence/strings.txt
# jadx: check `command -v jadx`; if absent, mark decompiled Java UNAVAILABLE
# and work from decoded smali/resources instead. Never invent Java source.
```

Reconstructed Android project layout (create only what evidence supports):

```
reconstructed/
  app/src/main/AndroidManifest.xml      # from decoded manifest
  app/src/main/java/<pkg>/...           # recovered Java if jadx; else UNAVAILABLE
  app/src/main/smali/<pkg>/...          # decoded smali when no Java recovery
  app/src/main/res/...                  # copied decoded resources
  app/src/main/assets/...               # copied app assets
  app/build.gradle                      # inferred deps only, tagged in REPORT.md
  BUILD.md                              # exact build command + real result
```

Tag every layer: manifest/resources = VERIFIED (decoded), smali = VERIFIED (recovered bytecode), Java = HIGH if decompiled, reconstructed UI/logic = as observed, backend/auth = UNKNOWN unless tested in an authorized environment.

## 4. Prove It Is Real (mandatory before saying "full")

```sh
# web
node --check reconstructed/assets/app.js     # if JS copied
curl -s -o /dev/null -w '%{http_code}' http://localhost:PORT/   # after serving scaffold
# apk
java -jar <TOOLS_DIR>/apktool.jar b work/apk-decoded -o out/rebuilt-unsigned.apk
# any target
sha256sum <original> > evidence/original-after.sha256
diff evidence/original.sha256 evidence/original-after.sha256   # must be empty
```

Then write exact outputs into REPORT.md sections G (Validation) and I (Confidence). No output = no claim.

## 5. What "Full Source" Honestly Means

- **Full** = complete, organized, buildable project tree covering every component that evidence supports, with stubs/tags for the rest.
- **Not full** = copying one HTML file and claiming the backend, database, and auth are reproduced.
- Always enumerate: original found / recovered / reconstructed / estimated / unknown (5 categories from SKILL.md Phase 6). If any category is non-empty with unknowns, say so in the final answer even while delivering the tree.
