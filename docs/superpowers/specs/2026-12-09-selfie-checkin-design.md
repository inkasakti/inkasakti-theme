# Desain: Absen wajib swafoto di `inkasakti_theme`

Status: **disetujui pemilik 2026-12-09** (dibangun di dalam `inkasakti_theme`)
Tanggal: 2026-12-09
Server: ERPNext v16 + Frappe HR v16, `erp.inkasakti.co.id`, bench site `site1.local`
Repo: `inkasakti/inkasakti-theme`

## 1. Maksud dan alasan

Absen karyawan lewat app Frappe HR di HP harus bisa dipercaya. Setiap check-in dan check-out **wajib menyertakan foto yang diambil langsung dari kamera saat itu juga**, bukan dari galeri. Dengan begitu tidak ada titip absen atau foto lama. Foto disimpan **30 hari**, lalu dihapus otomatis.

Saat ini (9 Des 2026) semua 7 absen di sistem masuk lewat app HP dengan GPS; belum ada dari mesin fingerprint.

## 2. Tujuan

1. Check-in/check-out dari app HR (`/hrms`) dan dari desk **tidak bisa disimpan tanpa swafoto langsung**.
2. Kamera hanya dari kamera depan secara langsung (`getUserMedia`); tidak ada pilihan unggah file atau galeri.
3. Swafoto, waktu server, dan GPS tersimpan bersama di satu dokumen Employee Checkin.
4. Foto otomatis dihapus setelah N hari (default 30, bisa diatur). Catatan absennya tetap ada.
5. Tidak ada file Frappe/ERPNext/HRMS yang diubah; aman saat `bench update`.

## 3. Bukan tujuan

- Pengenalan wajah atau pencocokan identitas (face recognition). Sistem memastikan ada wajah asli di depan kamera, bukan siapa orangnya.
- Geofencing. Fitur bawaan HRMS (Shift Location, radius) tetap bisa dipakai terpisah.
- Aplikasi Android/iOS native.

## 4. Anti-tujuan

- Ada jalan menyimpan absen tanpa swafoto baru: lewat REST API, mengisi kolom foto dengan file lama, atau mengirim ulang foto yang sama.
- Data dari mesin fingerprint ditolak.
- Foto bisa dilihat karyawan lain.
- Absen gagal karena hal di luar kendali karyawan tanpa pesan yang jelas.
- Rusak atau hilang setelah HRMS di-update.

## 5. Batasan

- Kamera di browser hanya jalan di **HTTPS**. Situs sudah HTTPS lewat Cloudflare Tunnel.
- HP karyawan beragam dan kuota data terbatas. Aset deteksi wajah (MediaPipe) harus dimuat sekali lalu di-cache, dan hanya model wajah yang diambil.
- HRMS v16: tombol check-in punya `id="open-checkin-modal"` dan membuka `ion-modal`. Panel HRMS memuat ulang daftar absen sendiri lewat socket (`list_update`) setiap ada Employee Checkin baru.
- Lisensi: kode diambil dari `suhana-3311/employee_attendance_customization` (MIT, © 2026 suhana-3311). MediaPipe berlisensi Apache 2.0. Keduanya wajib dicantumkan.

## 6. Pendekatan

| | Pendekatan | Trade-off | Keputusan |
|---|---|---|---|
| **A** | **Tambahkan ke `inkasakti_theme`, di modul `inkasakti_theme/selfie/` sendiri, memakai ulang kode MIT** | Satu app dan satu pemasangan; aturan HR ikut app theme, tapi dipisah per folder dan bisa dimatikan lewat `require_selfie` | **Dipilih pemilik** (mengganti B: repo baru tidak bisa dibuat dari sesi ini, pemilik ingin satu app) |
| B | App terpisah `inkasakti_hr` | Pemisahan paling rapi; satu repo dan pemasangan tambahan | Awalnya dipilih, lalu diganti A |
| C | Pasang app komunitas apa adanya | Menimpa `CheckInPanel.vue` HRMS, hilang setiap update, hanya untuk HRMS v15, tanpa GPS dan tanpa hapus otomatis | Ditolak |

### Yang dipakai ulang dari repo MIT

| Bagian | Asal | Perubahan untuk Inkasakti |
|---|---|---|
| Validasi dan penyimpanan foto (base64 → PIL verify → File privat → lampirkan ke checkin) | `attendance.py` | Ditambah GPS, token sekali pakai, aturan yang tidak bisa diakali (§7.2) |
| Deteksi wajah langsung (lingkaran, mata terbuka, menghadap kamera, ketajaman, burst 3 frame) | `public/js/selfie_checkin.js` | Dijadikan lapisan (overlay) di atas app HR, bukan halaman sendiri; deteksi tangan dibuang; teks Indonesia; gaya token Inkasakti |
| Aset MediaPipe (`vision_bundle.esm.js`, wasm, `face_landmarker.task`) | `public/vendor/mediapipe` | Hanya model wajah; `hand_landmarker.task` tidak disertakan |
| Patch `CheckInPanel.vue` + skrip instalasi | `frontend_patch/` | **Tidak dipakai.** Diganti penyadapan tombol dari luar (§7.3) |

## 7. Desain

### 7.1 Struktur (di dalam app `inkasakti_theme`)

```
inkasakti_theme/
  hooks.py                    + doc_events, scheduler_events, fixtures; required_apps += hrms
  inject.py                   + skrip & CSS kamera untuk /hrms
  selfie/__init__.py
  selfie/settings.py          baca Inkasakti HR Settings (dengan nilai default)
  selfie/rules.py             aturan validate + ik_source
  selfie/api.py               start() / submit() (whitelisted)
  selfie/images.py            validasi gambar + hash
  selfie/retention.py         hapus foto lama (harian)
  inkasakti_theme/doctype/inkasakti_hr_settings/   Single DocType
  fixtures/custom_field.json  ik_selfie, ik_selfie_removed_on, ik_source di Employee Checkin
  public/js/selfie_camera.js  lapisan kamera (ES module)
  public/css/spa/selfie.css
  public/vendor/mediapipe/    bundle + wasm + face_landmarker.task (Apache-2.0)
LICENSE-MEDIAPIPE.txt, NOTICE.md (+ suhana-3311 MIT, MediaPipe Apache-2.0)
```

### 7.2 Server

**Kolom baru di Employee Checkin** (fixture Custom Field):
- `ik_selfie` (Attach Image, read-only, *no copy*): file privat swafoto.
- `ik_selfie_removed_on` (Date, read-only): diisi saat foto dihapus karena kebijakan 30 hari, supaya HR tahu fotonya memang pernah ada.
- `ik_source` (Select `Kamera`/`Mesin`/`Manual`, read-only, tampil di list view): dari mana absen berasal.

**Pengaturan** (Single DocType `Inkasakti HR Settings`, menu *Inkasakti HR Settings*):

| Kolom | Jenis | Default | Arti |
|---|---|---|---|
| `require_selfie` | Check | 1 | **Wajib swafoto** untuk absen dari app HR dan desk |
| `exempt_device_logs` | Check | 1 | **Kecualikan absen dari mesin** fingerprint (data dengan `device_id`) dari kewajiban foto |
| `exempt_manual_entry` | Check | 1 | **Kecualikan input/upload manual** oleh HR (form desk dan Data Import / upload Excel-CSV) dari kewajiban foto |
| `exempt_roles` | Small Text | `System Manager`, `HR Manager` | Peran yang dianggap "HR" untuk dua pengecualian di atas. **User yang dipakai mesin fingerprint untuk sinkronisasi harus punya salah satu peran ini.** |
| `selfie_retention_days` | Int | 30 | Foto dihapus setelah sekian hari (minimal 1) |

Pengecualian dibatasi ke peran HR supaya karyawan tidak bisa mengaku-aku sebagai mesin (mengisi `device_id` sendiri) atau sebagai "input manual" lewat API.

**API `inkasakti_theme.selfie.api.start()`** (POST, login wajib): mengembalikan nama karyawan, aksi berikutnya (IN/OUT, logika sama dengan HRMS), dan **token sekali pakai** (acak, disimpan di cache Redis selama 120 detik, terikat ke user).

**API `inkasakti_theme.selfie.api.submit(token, image, latitude, longitude)`** (POST):
1. Token wajib cocok dengan user dan belum kedaluwarsa, lalu langsung dihapus (sekali pakai). Ini mencegah orang mengunggah foto dari galeri lewat API tanpa melewati layar kamera; token hanya diterbitkan oleh layar kamera.
2. Gambar: base64 → maksimal 5 MB → PIL `verify` → hanya JPEG/PNG.
3. Gambar ditolak jika hash SHA-256-nya sama dengan foto lain milik karyawan yang sama dalam 30 hari terakhir (kirim ulang foto yang sama).
4. Jam diambil dari server (`now_datetime()`), bukan dari HP.
5. Membuat Employee Checkin (`employee`, `log_type`, `time`, `latitude`, `longitude`, `ik_selfie`) dengan `frappe.flags.ik_selfie_checkin = True`, lalu melampirkan File ke dokumen itu.
6. Gagal di tengah jalan → File yang sudah dibuat dihapus.

**Aturan `validate` Employee Checkin** (doc_events), hanya untuk dokumen baru, diperiksa berurutan:
1. `require_selfie` mati → lolos.
2. `frappe.flags.ik_selfie_checkin` aktif (berasal dari API swafoto di atas) → lolos.
3. **Dari mesin:** `device_id` terisi, `exempt_device_logs` aktif, dan user punya peran di `exempt_roles` → lolos.
4. **Input/upload manual:** `exempt_manual_entry` aktif dan user punya peran di `exempt_roles` (berlaku untuk form desk maupun Data Import; Data Import berjalan atas nama user yang mengunggah) → lolos.
5. Selain itu ditolak: "Absen harus dilakukan lewat kamera di app Inkasakti HR."

Absen yang lolos lewat nomor 3 atau 4 diberi penanda `ik_source` (Select: `Kamera`, `Mesin`, `Manual`, read-only) supaya HR bisa memfilter sumber absen. Absen dari API swafoto diberi `Kamera`.

Mengisi kolom `ik_selfie` lewat REST API tidak cukup untuk lolos, karena yang dicek adalah flag, bukan isi kolom.

**Hak akses foto:** File privat dengan `attached_to_doctype = Employee Checkin`. Frappe hanya memberi akses ke user yang bisa membaca Employee Checkin tersebut: karyawan sendiri (izin bawaan HRMS untuk role Employee, record miliknya), HR Manager, HR User, dan System Manager. Ini perlu dicek di server (§9).

### 7.3 Layar kamera di app HR (tanpa mengubah HRMS)

`inject.py` menambahkan `<script type="module" src="/assets/inkasakti_theme/js/selfie_camera.js">` dan `css/spa/selfie.css` ke halaman `/hrms`, ikut dalam tag yang sama dengan theme (tidak dobel, tidak pernah merusak halaman).

`selfie_camera.js`:
1. Memasang listener `click` di `document` pada fase *capture*. Jika target ada di dalam `#open-checkin-modal`, event dihentikan (`stopImmediatePropagation` + `preventDefault`), sehingga modal HRMS tidak terbuka.
2. Memanggil `start()`, lalu membuka lapisan layar penuh: video kamera depan, bingkai oval, teks status ("Posisikan wajah di dalam lingkaran"), jam server, dan status lokasi.
3. Sambil itu meminta GPS (`getCurrentPosition`, akurasi tinggi, batas 15 detik).
4. Deteksi wajah MediaPipe berjalan; setelah 3 frame bagus berturut-turut, foto diambil otomatis (logika repo MIT). Karyawan melihat pratinjau, lalu memilih **Ulangi** atau **Kirim** (tombol kuning, teks hitam).
5. `submit()` berhasil → lapisan ditutup, muncul toast "Check-in berhasil", dan panel HRMS memuat ulang sendiri lewat socket.
6. Gagal → pesan jelas dalam bahasa Indonesia, lapisan tetap terbuka untuk mencoba lagi.
   - Kamera ditolak: "Izinkan akses kamera untuk situs ini di pengaturan browser, lalu coba lagi."
   - GPS gagal: absen tetap dikirim dengan lat/long 0. Aturan geofence HRMS, kalau diaktifkan, yang memutuskan.

**Aset MediaPipe** dimuat saat lapisan pertama kali dibuka (bukan saat app dimuat) dan di-cache browser. Kalau gagal dimuat (jaringan lemah), setelah 10 detik muncul tombol rana manual. Foto tetap diambil langsung dari kamera, hanya tanpa panduan otomatis.

**Desk:** tombol "Check In" di desk tidak dibuat ulang. Pengguna desk yang bukan HR akan menerima pesan aturan di §7.2 dan diarahkan ke app HR.

### 7.4 Penghapusan otomatis

Tugas `daily` (`scheduler_events`): untuk setiap Employee Checkin dengan `ik_selfie` terisi dan `time` lebih lama dari `selfie_retention_days` hari → hapus File-nya (`frappe.delete_doc`, `force`), kosongkan `ik_selfie`, isi `ik_selfie_removed_on`. Diproses per batch 500 dan di-commit per batch. Riwayat absen (jam, GPS) tidak disentuh.

### 7.5 Tampilan

Mengikuti token Inkasakti: `tokens.css` sudah dimuat di `/hrms` oleh theme, jadi `selfie.css` cukup memakai `var(--ik-*)`. Lapisan berlatar `--ik-night`, bingkai wajah kuning, tombol kirim kuning dengan teks hitam.

```
┌─────────────────────────┐
│ ✕              Check-in │
│                         │
│   ╭───────────────╮     │
│   │  (video depan) │    │
│   │   ⬭ bingkai    │    │
│   ╰───────────────╯     │
│ Posisikan wajah di      │
│ dalam lingkaran         │
│ 08:29 · Lokasi ✓        │
│                         │
│ [ Ulangi ]  [ Kirim ]   │
└─────────────────────────┘
```

## 8. Keputusan builder (bisa dikoreksi)

- Swafoto **kamera depan**, otomatis memotret saat wajah valid, dengan pratinjau sebelum dikirim.
- Token sekali pakai 120 detik plus tolak foto duplikat (hash).
- Pengecualian mesin dan input/upload manual masing-masing punya sakelar sendiri (default aktif) dan hanya berlaku untuk peran di `exempt_roles` (default System Manager, HR Manager).
- GPS gagal tidak memblokir absen.
- Deteksi tangan dari repo asal dibuang (hemat sekitar 7 MB per HP).
- Nama kolom berprefix `ik_`.

## 9. Verifikasi

Tanpa server (di repo):
- Tes Python dengan stub `frappe`: token (cocok, kedaluwarsa, sekali pakai, user lain), validasi gambar (bukan gambar, >5 MB, GIF, duplikat), aturan validate (flag; mesin dengan/tanpa peran HR, sakelar mati; manual dengan/tanpa peran HR, sakelar mati; karyawan mengisi `device_id` sendiri ditolak; tanpa foto ditolak; mengisi `ik_selfie` lewat API ditolak; `ik_source` terisi benar), retensi (hanya yang lebih lama dari N hari, kolom dikosongkan, tanggal diisi), injeksi idempoten.
- Tes Node: penyadapan klik hanya untuk `#open-checkin-modal`, teks Indonesia, tidak ada `<input type=file>` di lapisan.

Di server (manual, oleh pemilik):
- Check-in dan check-out di HP → foto, jam, dan GPS tersimpan.
- Coba absen dari desk sebagai karyawan → ditolak dengan pesan.
- Upload Employee Checkin lewat Data Import sebagai HR Manager → diterima, `ik_source` = Manual. Matikan `exempt_manual_entry` → upload ditolak.
- Absen dengan `device_id` oleh user mesin (peran HR Manager) → diterima, `ik_source` = Mesin.
- Karyawan A tidak bisa membuka foto karyawan B.
- Ubah `selfie_retention_days` jadi 1, jalankan `bench --site site1.local execute inkasakti_theme.selfie.retention.purge` → foto lama hilang, absennya tetap ada.

## 10. Pemasangan / update

```bash
cd apps/inkasakti_theme && git pull && cd ../..
bench --site site1.local migrate          # membuat DocType pengaturan dan kolom baru
bench build --app inkasakti_theme && bench --site site1.local clear-cache && bench restart
```

## 11. Yang diserahkan ke builder

Rincian UI lapisan dalam batas §7.5, nilai ambang deteksi (mulai dari nilai repo asal), dan pesan-pesan teks selain yang disebut di atas.
