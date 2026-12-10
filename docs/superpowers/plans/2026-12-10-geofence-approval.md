# Radius kantor + persetujuan absen luar area: rencana implementasi

> Dieksekusi langsung (inline) di sesi ini dengan superpowers:executing-plans.

**Goal:** Absen kamera di luar radius 350 m dari kantor tersimpan sebagai "Menunggu persetujuan" dan tidak dihitung hadir sampai penanggung jawab menyetujui. Oval wajah dikecilkan ke setengah luasnya.

**Spec:** docs/superpowers/specs/2026-12-10-geofence-approval-design.md

## Global constraints
- Kantor: lat -2.559865, lon 140.714109. Radius default **350** m.
- Status yang dipakai: "Di area kantor", "Menunggu persetujuan", "Disetujui", "Ditolak".
- Alasan yang dipakai: "Perjalanan dinas", "Kerja lapangan". Keterangan wajib diisi, maksimal 140 karakter.
- Jarak dihitung di server dengan haversine, R = 6 371 000 m.
- Penerima notifikasi tambahan default: `Administrator`.
- Oval: `CIRCLE_RX 0.24`, `CIRCLE_RY 0.32`, `MIN_FACE_HEIGHT 0.20`, CSS `48%` × `64%`.
- Versi aplikasi: 1.2.0.
- Test: `python3 -m unittest discover -s tests` dan `node --test tests/js/*.test.mjs`.

## Review focus
1. Absen kamera tanpa GPS (lat/long kosong atau 0) → "Menunggu persetujuan", dan wajib pilih alasan.
2. Pengaturan radius mati atau koordinat kantor 0/0 → semua "Di area kantor" (perilaku 1.1.0).
3. `review()` dipanggil untuk absen yang sudah diputuskan → ditolak, tidak memutuskan ulang.
4. `review()` oleh karyawan biasa yang bukan penanggung jawab → PermissionError.
5. Alasan di luar daftar atau keterangan > 140 karakter → ditolak.

## Tasks
1. **geo + settings**
   - `selfie/geo.py`: `distance_m(lat1, lon1, lat2, lon2) -> float` dan `classify(s, lat, lon) -> (status, distance|None)`.
   - `Settings` ditambah `office_lat`, `office_lon`, `office_radius_m`, `require_office_radius`, `notify_users`.
   - Test: `tests/test_selfie_geo.py` dan `test_selfie_settings`.
2. **approval**
   - `selfie/approval.py`: `approver_for(employee) -> user|None`, `recipients(doc) -> list`, `notify_pending(doc)`, `review(name, decision)`.
   - Test: `tests/test_selfie_approval.py`.
3. **api**
   - `start()` mengembalikan `office`.
   - `submit(..., reason=None, note=None)` mengklasifikasi lokasi, mewajibkan alasan dan keterangan di luar area, mengisi field `ik_*` dan `skip_auto_attendance`, lalu memanggil `notify_pending`.
   - Test: `test_selfie_api`.
4. **Doctype, fixtures, desk**
   - Field baru di Settings JSON.
   - Tujuh Custom Field `ik_*` di fixtures.
   - Hook `doctype_js` mengarah ke `public/js/employee_checkin.js` (tombol Setujui/Tolak dan indikator).
   - Versi 1.2.0.
   - Test: `test_hooks`, `test_selfie_fixtures` (baru), `tests/js/checkin_form.test.mjs`.
5. **Kamera**
   - `selfie_core.js` ditambah `distanceLabel(m)`, `needsReason(status)`, `canSend(state)`.
   - `selfie_camera.js` mendapat oval kecil, baris jarak, pemilih alasan dan keterangan, dan pesan sukses "menunggu persetujuan".
   - CSS oval 48% × 64% dan gaya pemilih.
   - Test: `tests/js/selfie.test.mjs` dan browser smoke.
6. **README, push main, deploy** (migrate, build, clear-cache, restart), lalu verifikasi lewat Frappe MCP.
