# Selfie Check-in (inkasakti_theme) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Check-in/check-out dari app HR dan desk wajib swafoto langsung dari kamera; pengecualian untuk mesin dan input/upload manual HR bisa diatur; foto dihapus otomatis setelah N hari.

**Architecture:** Modul `inkasakti_theme/selfie/` (server) + DocType Single `Inkasakti HR Settings` + Custom Field di Employee Checkin. Lapisan kamera `selfie_camera.js` disisipkan ke `/hrms` oleh `inject.py` dan mencegat tombol `#open-checkin-modal`. Deteksi wajah memakai kode MIT suhana-3311 + MediaPipe (Apache-2.0).

**Tech Stack:** Frappe/HRMS v16 hooks (`doc_events`, `scheduler_events`, `fixtures`), Python 3 + Pillow, `frappe.cache` (Redis), vanilla ES module + MediaPipe tasks-vision, `unittest` + `node:test`.

**Spec:** `docs/superpowers/specs/2026-12-09-selfie-checkin-design.md`

## Global Constraints

- Tidak mengubah file Frappe/ERPNext/HRMS. Semua lewat hooks dan `after_request`.
- `required_apps = ["erpnext", "hrms"]`.
- Nama kolom Custom Field: `ik_selfie` (Attach Image, read_only, no_copy), `ik_selfie_removed_on` (Date, read_only), `ik_source` (Select `\nKamera\nMesin\nManual`, read_only, in_list_view, in_standard_filter). insert_after: `longitude`.
- Pengaturan (`Inkasakti HR Settings`): `require_selfie`=1, `exempt_device_logs`=1, `exempt_manual_entry`=1, `exempt_roles`="System Manager\nHR Manager", `selfie_retention_days`=30 (min 1). Default berlaku juga bila dokumen belum pernah disimpan.
- Token: `frappe.cache.set_value(f"ik_selfie_token:{token}", user, expires_in_sec=120)`, sekali pakai.
- Gambar: maks 5 MB, hanya JPEG/PNG (PIL `verify`), tolak SHA-256 duplikat milik karyawan sama dalam `selfie_retention_days` hari terakhir.
- Waktu absen = `now_datetime()` server.
- Pesan penolakan: `"Absen harus dilakukan lewat kamera di app Inkasakti HR."`
- Tidak ada `<input type="file">` di lapisan kamera; hanya `getUserMedia({video:{facingMode:"user"}})`.
- Aset MediaPipe: `vision_bundle.esm.js`, `wasm/*` (4 file), `models/face_landmarker.task`. Tanpa `hand_landmarker.task`.
- Hex hanya di `tokens.css`/`brand.py` (aturan theme tetap berlaku untuk `css/spa/selfie.css` dan `js/selfie_camera.js`).
- Kredit: `NOTICE.md` + `LICENSE-MEDIAPIPE.txt`.
- Versi app naik ke `1.1.0`.

## Review Focus

1. **Karyawan mengisi `device_id` sendiri lewat REST** → harus ditolak (tanpa peran HR). Tes: Task 2 `test_employee_with_device_id_rejected`.
2. **Karyawan insert Employee Checkin lewat REST dengan `ik_selfie` berisi file lama** → ditolak. Tes: Task 2 `test_selfie_field_alone_not_enough`.
3. **Token dipakai dua kali / oleh user lain / kedaluwarsa** → ditolak. Tes: Task 3.
4. **Insert gagal setelah File dibuat** → File dihapus, tidak ada foto yatim. Tes: Task 3 `test_file_removed_when_checkin_fails`.
5. **Pengaturan belum pernah disimpan (DocType baru setelah migrate)** → default spec dipakai, bukan None. Tes: Task 1 `test_defaults_when_unsaved`.

---

### Task 1: Pengaturan, kolom, hooks

**Files:**
- Create: `inkasakti_theme/inkasakti_theme/doctype/__init__.py`, `.../doctype/inkasakti_hr_settings/{__init__.py, inkasakti_hr_settings.json, inkasakti_hr_settings.py}`, `inkasakti_theme/selfie/__init__.py`, `inkasakti_theme/selfie/settings.py`, `inkasakti_theme/fixtures/custom_field.json`
- Modify: `inkasakti_theme/hooks.py`, `inkasakti_theme/__init__.py` (1.1.0)
- Test: `tests/test_selfie_settings.py`; extend `tests/helpers.py` with a richer `stub_frappe()` (flags, cache dict with TTL ignore, get_roles, session.user, throw→ValidationError, get_cached_doc, utils)

**Interfaces:**
- Produces: `settings.get() -> Settings` (dataclass: `require_selfie: bool, exempt_device_logs: bool, exempt_manual_entry: bool, exempt_roles: set[str], retention_days: int`). DocType JSON `issingle: 1`, module `Inkasakti Theme`, permissions System Manager + HR Manager (read/write).

- [ ] Tes: `test_defaults_when_unsaved` (get_cached_doc mengembalikan semua None → nilai default spec), `test_values_from_doc`, `test_retention_minimum_one`, `test_doctype_json_fields` (fieldnames sesuai spec, issingle 1), `test_fixture_fields` (3 Custom Field sesuai Global Constraints), `test_hooks_selfie` (`doc_events["Employee Checkin"]["validate"] == "inkasakti_theme.selfie.rules.validate"`, `scheduler_events["daily"]` berisi `inkasakti_theme.selfie.retention.purge`, fixtures filter `dt == Employee Checkin` dan `fieldname like ik_%`, `required_apps == ["erpnext", "hrms"]`, versi `1.1.0`)
- [ ] Jalankan → FAIL; implementasi; jalankan → PASS; commit `feat(selfie): settings, custom fields, hooks`

### Task 2: Aturan validate

**Files:** Create `inkasakti_theme/selfie/rules.py`; Test `tests/test_selfie_rules.py`

**Interfaces:**
- Consumes: `settings.get()`
- Produces: `validate(doc, method=None) -> None` (hanya `doc.is_new()`; set `doc.ik_source`), konstanta `REJECT_MESSAGE`, `FLAG = "ik_selfie_checkin"`

- [ ] Tes (doc palsu + stub frappe): `test_off_when_not_required`, `test_camera_flag_passes_and_marks_kamera`, `test_device_with_hr_role_passes_marks_mesin`, `test_device_switch_off_rejected`, `test_employee_with_device_id_rejected`, `test_manual_hr_passes_marks_manual`, `test_manual_switch_off_rejected`, `test_employee_plain_insert_rejected`, `test_selfie_field_alone_not_enough`, `test_existing_doc_untouched` (is_new False → tidak diperiksa, ik_source tidak diubah)
- [ ] FAIL → implementasi → PASS → commit `feat(selfie): validation rule with device and manual exemptions`

### Task 3: Gambar + API start/submit

**Files:** Create `inkasakti_theme/selfie/images.py`, `inkasakti_theme/selfie/api.py`; Test `tests/test_selfie_images.py`, `tests/test_selfie_api.py`

**Interfaces:**
- Produces: `images.decode(b64: str) -> tuple[bytes, str]` (content, "jpg"|"png"; terima juga data-URL); `images.sha256(content) -> str`; API `start() -> {"employee", "employee_name", "next_action": "IN"|"OUT", "token"}`; `submit(token, image, latitude=None, longitude=None) -> {"name", "log_type", "time"}`. File dibuat `is_private=1`, nama `ik-selfie-<hash10>.<ext>`, `content_hash` dipakai untuk duplikat (query File milik checkin karyawan yang sama, `creation` ≥ now − retention_days).

- [ ] Tes images (Pillow asli): jpeg ok, png ok, data-URL ok, gif ditolak, bukan gambar ditolak, >5 MB ditolak, base64 rusak ditolak.
- [ ] Tes api (stub): `test_start_requires_login`, `test_start_requires_active_employee`, `test_start_next_action` (log terakhir IN → OUT), `test_start_issues_token_120s`, `test_submit_token_once`, `test_submit_token_other_user`, `test_submit_token_expired`, `test_submit_sets_flag_server_time_gps`, `test_submit_duplicate_photo_rejected`, `test_file_removed_when_checkin_fails`, `test_flag_reset_after_submit`
- [ ] FAIL → implementasi → PASS → commit `feat(selfie): camera token and submit API`

### Task 4: Retensi

**Files:** Create `inkasakti_theme/selfie/retention.py`; Test `tests/test_selfie_retention.py`

**Interfaces:** `purge(batch_size: int = 500) -> int` (jumlah foto dihapus).

- [ ] Tes: hanya checkin dengan `ik_selfie` dan `time < now − retention_days`; File dihapus (force); `ik_selfie=None`, `ik_selfie_removed_on=today` via `frappe.db.set_value(..., update_modified=False)`; commit per batch; File yang sudah tidak ada tidak membuat error.
- [ ] FAIL → implementasi → PASS → commit `feat(selfie): daily photo retention`

### Task 5: Lapisan kamera + injeksi

**Files:**
- Create: `inkasakti_theme/public/js/selfie_camera.js`, `inkasakti_theme/public/js/selfie_core.js` (logika murni: `shouldIntercept(target)`, `nextLabel(action)`, `messageFor(error)`), `inkasakti_theme/public/css/spa/selfie.css`, `inkasakti_theme/public/vendor/mediapipe/**` (disalin dari repo MIT, tanpa hand model), `LICENSE-MEDIAPIPE.txt`
- Modify: `inkasakti_theme/inject.py` (`/hrms` → + `spa/selfie.css` + `<script type="module" src=".../js/selfie_camera.js">`), `tests/test_tokens.py` (abaikan `public/vendor/`)
- Test: `tests/js/selfie.test.mjs`, extend `tests/test_inject.py`

**Interfaces:**
- Consumes: API `inkasakti_theme.selfie.api.start/submit`
- Produces: global `window.ik_selfie = { open(), close() }`; core exported via `window.ik_selfie_core`.

- [ ] Tes Node: intercept hanya untuk elemen di dalam `#open-checkin-modal`; `nextLabel("IN") == "Check-in"`; pesan kamera ditolak (NotAllowedError) dalam bahasa Indonesia; file JS lapisan tidak mengandung `type="file"` atau `capture=`; memakai `facingMode: "user"`. Tes Python: `/hrms` memuat `js/selfie_camera.js` sebagai module + `spa/selfie.css`, app lain tidak; idempoten.
- [ ] Logika deteksi wajah diadaptasi dari `selfie_checkin.js` (MIT): konstanta ambang sama, tanpa HandLandmarker, fallback tombol rana manual setelah 10 detik bila MediaPipe gagal.
- [ ] FAIL → implementasi → PASS → commit `feat(selfie): camera overlay for the HR app`

### Task 6: Teks, legal, dokumen

**Files:** Modify `inkasakti_theme/translations/id.csv`, `NOTICE.md`, `README.md`, `docs/design-system.md` (bagian lapisan kamera)

- [ ] Tes: `test_notice_credits_selfie_sources` (NOTICE menyebut suhana-3311 MIT dan MediaPipe Apache-2.0; `LICENSE-MEDIAPIPE.txt` ada); README memuat `bench --site site1.local migrate` dan bagian "Absen swafoto"; semua string `_("...")` di `selfie/*.py` punya terjemahan atau sudah Indonesia.
- [ ] FAIL → implementasi → PASS → commit `docs(selfie): credits, README, translations`
