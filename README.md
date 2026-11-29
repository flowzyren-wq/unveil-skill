# Unveil

Bongkar aplikasi dari artifact-nya dan pahami isinya — file, resource, komponen, stack, dan perilaku — dengan bukti untuk tiap kesimpulan.

## Kenapa ini ada

Reverse engineering sering berhenti di "lihat struktur folder" atau "decompile terus copy kode". Itu bukan pemahaman. Unveil memaksa tiap klaim punya penunjuk artifact, tiap layer tuntas sebelum lanjut, dan tiap rekonstruksi diuji terhadap target aslinya.

Cocok untuk: APK/IPA yang sumbernya hilang, frontend yang perlu direkonstruksi dari HTML yang tersimpan, layanan yang perlu dipetakan dari HAR/log, atau proyek open-source yang mau dipelajari strukturnya.

## Instalasi

Cukup agent yang bisa baca `SKILL.md`. Nggak ada dependency Python — semua script pakai stdlib.

| Agent | Taruh skill di |
|---|---|
| Hermes | `~/.hermes/skills/<kategori>/unveil-skill/` |
| Claude Code | `~/.claude/skills/unveil-skill/` |
| Codex / ChatGPT | `~/.agents/skills/unveil-skill/` |
| Cursor | `<project>/.cursor/skills/unveil-skill/` |

Repo ini sudah nyediain symlink `.agents/skills/unveil-skill` dan `.cursor/skills/unveil-skill` yang nunjuk ke root, jadi setelah clone tinggal dipakai. Kalau mau copy ke lokasi lain, pakai `cp -RL` supaya symlink-nya kebaca isinya:

```bash
git clone <url-repo-ini> unveil-skill
cp -RL unveil-skill ~/.claude/skills/unveil-skill             # Claude Code
cp -RL unveil-skill ~/.agents/skills/unveil-skill             # Codex
cp -RL unveil-skill <project>/.cursor/skills/unveil-skill     # Cursor
```

Windows: aktifkan `git config --global core.symlinks true` sebelum clone, atau pakai `cp -RL` di atas.

Tool opsional yang dipakai alur APK: `aapt2`, `apktool`, `jadx`, `uber-apk-signer`. Bisa dioverride lewat env `AAPT2`, `APKTOOL_JAR`, `JADX`, `SIGNER`. Script akan mencatat mana yang tersedia dan mana yang nggak.

## Pemakaian

Di agent, panggil skill `unveil` lalu kasih target dan pertanyaannya:

```text
unveil apk /path/to/app.apk — petakan komponen UI dan string brand-nya
unveil web https://example.com — rekonstruksi frontend-nya dari HTML yang gue simpan
unveil binary /usr/bin/foo — stack apa dan library apa yang dipakai
```

Atau jalankan intake manual:

```bash
python3 scripts/web_re_intake.py --input work/index.html --out out \
  --name target --base-url 'https://example.com/'
python3 scripts/verify_intake.py --out out --check-inputs --run-node
bash scripts/apk_intake.sh target.apk out/
```

Hasil: `out/evidence/` (hash + artifact asli), `out/src/analysis.json`, `out/REPORT.md`, dan `out/reconstructed/` kalau diminta.

## Struktur

```text
SKILL.md                  instruksi utama agent
references/               target playbooks, format bukti, alur web, reconstruction QA
scripts/                  web_re_intake.py, verify_intake.py, apk_intake.sh
```

## Yang dihasilkan

`REPORT.md` berisi peta arsitektur, daftar temuan + confidence, breakdown fitur, rencana rekonstruksi, source hasil rekonstruksi, hasil validasi diferensial, limitasi, dan laporan confidence. Tiap temuan bertanda `VERIFIED`, `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`, atau `UNAVAILABLE`.

## Prinsip

- File asli tidak pernah diubah; hash dicatat sebelum analisis.
- Hasil decompile diberi label `RECOVERED`, bukan source asli.
- Tidak ada klaim build/test tanpa output perintah asli.
- Kalau bukti tidak cukup, tulis UNKNOWN — jangan mengarang.

## Lisensi

MIT. Lihat `LICENSE`.
