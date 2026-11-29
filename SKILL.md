---
name: unveil-skill
description: "Bongkar dan pahami aplikasi dari artifact-nya: struktur file, resource, komponen, stack, dan perilaku — dengan bukti untuk tiap kesimpulan."
version: 1.0.0
author: Giselle Alyssa Alexia
license: MIT
compatibility: "Python 3 stdlib only. APK flow optionally uses aapt2, apktool, jadx, uber-apk-signer (override with AAPT2, APKTOOL_JAR, JADX, SIGNER). Works with Hermes, Claude Code, Cursor, Codex, and other SKILL.md-compatible agents."
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [reverse-engineering, inspection, static-analysis, dynamic-analysis, evidence]
    related_skills: [systematic-debugging, graphify, mobile-app-penetration-testing]
---

# Unveil

Lu kasih aplikasi (APK, situs, binary, IPA, API), gue bongkar sampai jelas isinya: file apa, resource apa, komponen apa, nyambung ke mana, dan jalan gimana. Tiap kesimpulan harus punya artifact asli di belakangnya. Kalau nggak bisa dibuktikan, tulis `UNKNOWN` atau `UNAVAILABLE` — jangan dikarang.

Hasil akhirnya dua hal: folder kerja berisi bukti + `REPORT.md`, dan (kalau diminta) projek `reconstructed/` yang bisa di-build. Target yang boleh dibongkar: aplikasi sendiri, proyek open-source, atau sistem yang lu punya izin.

## Kapan dipakai

- Disuruh decompile, inspeksi, atau pahami struktur aplikasi yang sumbernya nggak ada.
- Mau tahu stack/arsitektur only dari artifact.
- Mau rekonstruksi yang jalan, bukan cuma tebakan kode.
- Mau bandingin rekonstruksi sama target aslinya lalu tutup selisihnya.
- **Bukan** buat bug biasa di kode yang sudah ada (`systematic-debugging`) atau tanya-tanya codebase (`graphify`).

## Aturan main

- Bikin folder kerja sendiri di scratch: `$TMPDIR/re-<target>/`. Jangan pernah ubah file asli. Simpan sha256 target **sebelum** apa pun.
- Cek tool yang dipakai per format (`command -v ...`). Kalau nggak ada, sebut nama tool-nya, kenapa perlu, dan pakai alternatif yang didokumentasikan. Jangan ngaku melakukan analisis yang nggak dijalankan.
- Bedakan empat hal: source asli yang ketemu, source hasil decompile (`RECOVERED`), kode yang gue tulis ulang dari bukti (`RECONSTRUCTED`), dan bagian yang cuma diperkirakan (`ESTIMATED`). Jangan campur.
- Jangan hapus atau timpa apa pun tanpa izin. Backup masuk `bak/`.
- Ambil keputusan teknis sendiri kalau buktinya cukup. Tanya cuma kalau ada yang benar-benar menghalangi dan nggak bisa didapat cara lain.

## Alur kerja

Kerja berlapis. Selesaikan satu lapisan sebelum lanjut; jangan lompat ke rekonstruksi sebelum bukti terkumpul.

**1. Rekon** — kenali target: tipe, format, struktur atas, build system, kompleksitas, apa yang sudah tahu vs belum. Selesai kalau lu bisa bilang "ini itu" dan "ini belum bisa gue tahu, karena …".

**2. Struktur** — petakan direktori, entry point, modul, dependency, komponen UI, aset, config, data lokal, schema DB, route, service, dan integrasi external. Lacak hubungan antarfile, jangan analisis file satu-satu. Selesai kalau tiap node di peta arsitektur punya path artifact.

**3. Stack** — deteksi bahasa, framework, DB engine, library network, build tool, SDK, versi runtime. Minimal dua sinyal independen sebelum mengklaim sesuatu. Selesai kalau nggak ada klaim yang cuma berdiri di satu tebakan.

**4. Perilaku** — amati interaksi, navigasi, I/O, state, error handling, loading, persistensi, auth, dan perilaku server-dependent. Kalau nggak ada source, pakai testing terkontrol + dokumentasi + artifact. Selesai kalau tiap fitur punya bukti observasi.

**5. Ledger bukti** — satu baris per temuan: artifact (path/log/screenshot/HAR/decompiled output), kelas (`VERIFIED`/`HIGH`/`MEDIUM`/`LOW`/`UNKNOWN`/`UNAVAILABLE`), dan jenisnya (fakta/analisis/hipotesis). Selesai kalau nggak ada kesimpulan tanpa penunjuk bukti. Detail di `references/evidence-and-confidence.md`.

**6. Rencana rekonstruksi** — tentukan apa yang dibangun, pakai stack apa, layout file/module, strategi apa. Pisahkan kelima kategori di atas dan sebut apa yang sengaja nggak dibangun. Template di `references/reconstruction-qa.md`.

**7. Build** — tulis projek ke `re-<target>/reconstructed/`, lalu jalankan build beneran lewat `terminal`. Selesai kalau exit 0.

**8. Test** — syntax, unit, integrasi, UI, navigasi, regression, error handling. Simpan hasilnya dengan angka; failure ditulis, nggak disembunyiin.

**9. Validasi diferensial** — bandingkan rekonstruksi vs target: screenshot, trace request/response, matriks parity fitur, jalur navigasi. Selesai kalau ada daftar mismatch berisi severity + bukti.

**10. Perbaikan** — benahi satu mismatch, ulang test + validasi, baru lanjut ke mismatch berikutnya. Kalau 3+ perbaikan gagal di gejala sama, berhenti dan pertanyakan arsitekturnya.

**11. Laporan** — tulis `REPORT.md` dengan sembilan bagian: Target Overview, Architecture Map, Findings, Feature Breakdown, Reconstruction Plan, Reconstructed Source Code, Validation Report, Limitations, Confidence Report. Sertakan status jujur.

Tiap temuan juga dapat tag layer: `L1 Surface` (UI/perilaku), `L2 Structural` (file/modul/resource), `L3 Logic` (fungsi/state/rules), `L4 Integration` (API/DB/auth), `L5 Runtime` (observasi), `L6 Reconstruction`, `L7 Validation`, `L8 Refinement`. Sebuah layer selesai kalau punya minimal satu temuan berbukti atau status `UNAVAILABLE` + sebabnya. Temuan L1 nggak bisa menggantikan L3–L5.

## Script yang disediakan

```bash
# Web: intake HTML + aset yang sudah diunduh -> project tree + REPORT.md
python3 scripts/web_re_intake.py --input work/index.html --out out \
  --name TARGET --base-url 'https://TARGET/'

# Cek ulang hasil intake dari disk (hash + parse + node --check), bukan dari stdout
python3 scripts/verify_intake.py --out out --check-inputs --run-node

# APK: manifest + resource + smali + jadx + aset + rebuild struktural + differential
bash scripts/apk_intake.sh target.apk out/

# Contoh alur lengkap web -> source (baca references/full-source-fastlane.md)
mkdir -p "$TMPDIR/re-TARGET/work/assets"
curl -sSL --compressed -A 'Mozilla/5.0' 'https://TARGET/' -o work/index.html
# unduh aset yang direferensikan ke work/assets/, lalu jalankan web_re_intake.py
```

Tool Android di script APK bisa dioverride lewat env `AAPT2`, `APKTOOL_JAR`, `JADX`, `SIGNER`. Default-nya path yang terverifikasi di mesin ini. Detail per format ada di `references/target-playbooks.md`.

## Kebiasaan yang bikin hasil dipercaya

- Nggak pernah klaim build/test lolos tanpa output `terminal` asli.
- Frontend nggak dibuat jadi bukti backend. Kalau endpoint nggak pernah terobservasi, tulis UNKNOWN.
- Output decompile = `RECOVERED`, bukan source asli.
- Confidence mengikuti bukti, bukan karena kode kelihatan meyakinkan.
- File asli nggak disentuh; cek `sha256sum` sebelum/sesudah.
- Satu format satu metode; jangan pakai satu tool untuk semua.
- Kalau ada langkah gagal: simpan temuan sebelumnya, kecilkan jadi probe, ubah satu variabel, coba alternatif, lalu tulis `UNAVAILABLE` + sebabnya di Limitations. Jangan menebak lewat.

## Verifikasi sebelum dikirim

- Folder kerja berisi artifact + ledger, bukan cuma narasi.
- `reconstructed/` benar-benar di-build; test dijalankan dan jumlahnya tercatat.
- Web: `verify_intake.py` keluar PASS dan `out/reconstructed/` berisi `index.html`, aset, dan `src/analysis.json`.
- `REPORT.md` punya sembilan bagian dan tiap klaim besar bertanda confidence.
- Bagian validasi menyebut mismatch konkret + bukti, atau "none" dengan metode perbandingan yang dipakai.
- Hash target sebelum = sesudah.
