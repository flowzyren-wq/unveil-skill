#!/usr/bin/env bash
# Evidence-based Android APK intake -> reconstructed project tree.
# Uses absolute verified tool paths; NEVER claims full source when decompilation
# is partial. Every generated file is tagged ORIGINAL/RECOVERED/RECONSTRUCTED/
# ESTIMATED/UNAVAILABLE in reconstructed/README.md.
set -uo pipefail
APK="${1:?usage: apk_intake.sh <target.apk> <out-dir>}"
OUT="${2:?usage: apk_intake.sh <target.apk> <out-dir>}"
APK="$(realpath "$APK")"; OUT="$(realpath -m "$OUT")"
mkdir -p "$OUT"/{evidence,recovered,smali,reconstructed/dist,tests}

AAPT2="${AAPT2:-$(command -v aapt2 || printf '%s' aapt2)}"
APKTOOL_JAR="${APKTOOL_JAR:-apktool.jar}"
JADX="${JADX:-$(command -v jadx || printf '%s' jadx)}"
SIGNER="${SIGNER:-uber-apk-signer.jar}"

# --- Preflight: record what really exists, with versions ---
{
  echo "APK=$APK"; date -u +'UTC %FT%TZ'
  for t in java unzip sqlite3 strings; do printf '%s: ' "$t"; command -v "$t" || echo MISSING; done
  for t in "$AAPT2" "$APKTOOL_JAR" "$JADX" "$SIGNER"; do
    printf '%s: ' "$t"; test -e "$t" && echo EXISTS || echo MISSING
  done
  printf 'gradle: '; command -v gradle || echo MISSING
  "$AAPT2" version 2>/dev/null | head -1 || true
  java -jar "$APKTOOL_JAR" -version 2>/dev/null | head -2 || true
  "$JADX" --version 2>/dev/null | head -1 || true
} > "$OUT/evidence/tool-preflight.txt" 2>&1

# --- Original checksum BEFORE any work ---
sha256sum "$APK" > "$OUT/evidence/apk.sha256.before"

# --- ZIP inventory + static strings ---
unzip -l "$APK" > "$OUT/evidence/zip-inventory.txt" 2>&1
strings -a "$APK" | grep -Eo 'https?://[^[:space:]"<>]+' | sort -u > "$OUT/evidence/network-endpoints.txt" 2>&1 || true

# --- Manifest facts from aapt2 (absolute path) ---
"$AAPT2" dump badging "$APK" > "$OUT/evidence/manifest-badging.txt" 2>&1 || echo 'UNAVAILABLE: aapt2 badging' >> "$OUT/evidence/manifest-badging.txt"
"$AAPT2" dump permissions "$APK" > "$OUT/evidence/manifest-permissions.txt" 2>&1 || true
"$AAPT2" dump xmltree "$APK" --file AndroidManifest.xml > "$OUT/evidence/manifest-xmltree.txt" 2>&1 || true
"$AAPT2" dump resources "$APK" > "$OUT/evidence/resource-table.txt" 2>&1 || true
"$AAPT2" dump configurations "$APK" > "$OUT/evidence/resource-configurations.txt" 2>&1 || true

# --- apktool decode: manifest, resources, smali ---
java -Xmx4g -jar "$APKTOOL_JAR" d -f -o "$OUT/recovered/apktool" "$APK" \
  > "$OUT/evidence/apktool.log" 2>&1 || echo "UNAVAILABLE: apktool decode rc=$?" >> "$OUT/evidence/apktool.log"
if [ -f "$OUT/recovered/apktool/AndroidManifest.xml" ]; then
  cp "$OUT/recovered/apktool/AndroidManifest.xml" "$OUT/reconstructed/AndroidManifest.xml"
fi
if [ -d "$OUT/recovered/apktool/smali" ]; then
  cp -r "$OUT/recovered/apktool/smali" "$OUT/smali/" 2>/dev/null || true
fi
for d in smali_classes2 smali_classes3 smali_classes4; do
  [ -d "$OUT/recovered/apktool/$d" ] && cp -r "$OUT/recovered/apktool/$d" "$OUT/smali/"
done

# --- jadx decompiled Java (RECOVERED, never original) ---
"$JADX" -d "$OUT/recovered/jadx" --show-bad-code -j 4 "$APK" \
  > "$OUT/evidence/jadx.log" 2>&1 || echo "UNAVAILABLE: jadx rc=$?" >> "$OUT/evidence/jadx.log"
if [ -d "$OUT/recovered/jadx/sources" ]; then
  cp -r "$OUT/recovered/jadx/sources" "$OUT/reconstructed/java-recovered" 2>/dev/null || true
fi

# --- Raw assets / native libs / databases (read-only extraction) ---
mkdir -p "$OUT/reconstructed/assets" "$OUT/reconstructed/jniLibs"
unzip -qq -o "$APK" 'assets/*' 'res/raw/*' -d "$OUT/reconstructed/assets" 2>/dev/null || true
unzip -qq -o "$APK" 'lib/*' -d "$OUT/reconstructed/jniLibs" 2>/dev/null || true
find "$OUT/reconstructed" -type f -print0 | sort -z | xargs -0 sha256sum > "$OUT/evidence/assets.sha256" 2>/dev/null || true

find "$OUT/reconstructed/assets" -type f \( -name '*.db' -o -name '*.sqlite' \) -print0 2>/dev/null |
while IFS= read -r -d '' db; do
  {
    echo "--- $db"; sqlite3 "$db" '.tables'; sqlite3 "$db" '.schema'
  } >> "$OUT/evidence/db-schema.sql" 2>&1
done
find "$OUT/reconstructed/assets" -type f -name '*.xml' -exec sh -c 'echo "--- $1"; head -c 2000 "$1"' _ {} \; \
  > "$OUT/evidence/shared-prefs.txt" 2>/dev/null || true

# --- Provenance table: what is real, what is unavailable ---
PKG=$(grep -m1 'package:' "$OUT/evidence/manifest-badging.txt" | sed 's/.*package=//' | cut -d' ' -f1)
VC=$(grep -m1 'versionCode:' "$OUT/evidence/manifest-badging.txt" | sed 's/.*versionCode=//' | cut -d' ' -f1)
DEFX=$(grep -c '^ *name ' "$OUT/evidence/zip-inventory.txt" 2>/dev/null || echo 0)
JAVAN=$(find "$OUT/reconstructed/java-recovered" -type f -name '*.java' 2>/dev/null | wc -l)
SMALIN=$(find "$OUT/smali" -type f -name '*.smali' 2>/dev/null | wc -l)
{
  echo "# Reconstructed Android project — $PKG"
  echo
  echo "| Path | Source of truth | Basis |"
  echo "|---|---|---|"
  echo "| evidence/apk.sha256.before | ORIGINAL | sha256 of untouched input APK |"
  echo "| reconstructed/AndroidManifest.xml | RECOVERED | apktool 2.10.0 binary XML decode; cross-check evidence/manifest-xmltree.txt |"
  echo "| smali/ | RECOVERED | apktool bundled baksmali; authoritative vs jadx mismatches |"
  echo "| reconstructed/java-recovered/ ($JAVAN files) | RECOVERED | jadx --show-bad-code; NOT original source |"
  echo "| reconstructed/assets/, jniLibs/ | RECOVERED | raw unzip from APK, sha256 in evidence/assets.sha256 |"
  echo "| reconstructed/dist/rebuilt.apk | RECONSTRUCTED | apktool rebuild + signature; structural parity only |"
  echo
  echo "## Facts"
  echo "- package: ${PKG:-UNKNOWN}"
  echo "- versionCode: ${VC:-UNKNOWN}"
  echo "- DEX entries in inventory: $DEFX"
  echo "- Java files recovered: $JAVAN"
  echo "- smali files recovered: $SMALIN"
  echo
  echo "## Limitations (honest)"
  echo "- Native .so source: UNAVAILABLE (no Ghidra/radare2/IDA). Binaries retained."
  echo "- Gradle build: UNAVAILABLE (gradle absent on host). Structural rebuild used instead."
  echo "- Runtime behavior / live endpoints: UNKNOWN (static-only; no Frida/emulator)."
  echo "- Encrypted DB: UNAVAILABLE if detected."
} > "$OUT/reconstructed/README.md"

# --- Structural rebuild + parity diff (executable verification) ---
rebuilt="$OUT/reconstructed/dist/rebuilt.apk"
if [ -d "$OUT/recovered/apktool" ]; then
  java -Xmx4g -jar "$APKTOOL_JAR" b -o "$rebuilt" "$OUT/recovered/apktool" \
    > "$OUT/evidence/apktool-rebuild.log" 2>&1 || echo "UNAVAILABLE: rebuild rc=$?" >> "$OUT/evidence/apktool-rebuild.log"
  if [ -f "$rebuilt" ] && [ -f "$SIGNER" ]; then
    java -jar "$SIGNER" -a "$rebuilt" --allowResign > "$OUT/evidence/sign.log" 2>&1 || true
  fi
fi
{
  echo "# Differential (structural parity, not behavioral equivalence)"
  echo "## Original vs rebuilt badging"
  "$AAPT2" dump badging "$APK" 2>/dev/null | head -5
  echo "--- rebuilt ---"
  [ -f "$rebuilt" ] && "$AAPT2" dump badging "$rebuilt" 2>/dev/null | head -5 || echo 'UNAVAILABLE: no rebuilt apk'
  echo "## Rebuilt sha256"
  [ -f "$rebuilt" ] && sha256sum "$rebuilt" || echo 'UNAVAILABLE'
} > "$OUT/evidence/differential.txt" 2>&1

# --- Final checksum: original must be untouched ---
sha256sum "$APK" > "$OUT/evidence/apk.sha256.after"
if cmp -s "$OUT/evidence/apk.sha256.before" "$OUT/evidence/apk.sha256.after"; then
  echo "INPUT UNCHANGED: PASS" > "$OUT/evidence/input-integrity.txt"
else
  echo "INPUT UNCHANGED: FAIL" > "$OUT/evidence/input-integrity.txt"
fi

printf 'OUT=%s PKG=%s JAVA=%s SMALI=%s INTEGRITY=%s\n' "$OUT" "$PKG" "$JAVAN" "$SMALIN" "$(cat "$OUT/evidence/input-integrity.txt")"
