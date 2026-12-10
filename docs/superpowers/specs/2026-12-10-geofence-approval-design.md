# Radius kantor 350 m + persetujuan absen luar area — desain

Tanggal: 2026-12-10 · Disetujui (radius 350 m) · Versi target: 1.2.0 · Pendekatan: **A** (absen tetap masuk, menunggu persetujuan)

## Tujuan dan alasan

Absen swafoto (1.1.0) sudah membuktikan *siapa* yang absen. Versi ini menambahkan *di mana*.

- Absen di dalam radius 350 m dari kantor Inkasakti otomatis valid.
- Absen di luar radius tetap masuk, tapi hanya boleh untuk perjalanan dinas atau kerja lapangan, dan wajib disetujui penanggung jawab sebelum dihitung hadir.

Selain itu, oval panduan wajah dikecilkan supaya latar belakang ikut terekam sebagai bukti lokasi.

## Sasaran
1. Oval kamera menjadi setengah luas sebelumnya, dari 68% × 90,7% menjadi 48% × 64% layar. Batas minimal tinggi wajah turun dari 0,28 ke 0,20.
2. Radius kantor bisa diatur di **Inkasakti HR Settings**:
   - Lat: -2.559865
   - Lon: 140.714109
   - Radius: 350 m
3. Status lokasi setiap absen kamera:
   - **Di area kantor**: jarak ≤ radius, langsung dihitung hadir.
   - **Menunggu persetujuan**: di luar radius atau GPS tidak terbaca. Absen tidak dihitung hadir dulu (`skip_auto_attendance = 1`).
   - **Disetujui**: dihitung hadir (`skip_auto_attendance = 0`).
   - **Ditolak**: tetap tidak dihitung.
4. Di luar radius, karyawan wajib memilih alasan dan mengisi keterangan singkat:
   - **Perjalanan dinas** (ke luar kota)
   - **Kerja lapangan** (di luar kantor, dalam kota)
5. Penanggung jawab ditentukan dengan urutan berikut:
   1. User milik `reports_to` karyawan.
   2. Jika kosong, `leave_approver`.
   3. Jika masih kosong, hanya penerima tambahan.

   Penerima tambahan diatur di Settings, defaultnya `Administrator`. Penanggung jawab dan penerima tambahan mendapat notifikasi (lonceng ERP, dengan email mengikuti pengaturan notifikasi masing-masing user).
6. Tombol **Setujui** / **Tolak** ada di form Employee Checkin. Yang boleh menekannya: penanggung jawab, penerima tambahan, HR Manager, dan System Manager. Setelah diputuskan, karyawan menerima notifikasi hasilnya.

## Bukan sasaran
- Absen dari mesin (sumber "Mesin") dan input manual HR (sumber "Manual") tidak dicek radiusnya.
- Tidak ada pengajuan penugasan di muka (itu pendekatan B).
- Tidak ada halaman persetujuan khusus di app HP. Persetujuan dilakukan dari ERP desk.
- Tidak ada lebih dari satu lokasi kantor. Satu titik dulu.

## Anti-sasaran (gagal walau jalan)
- Karyawan bisa lolos di luar radius dengan memalsukan jarak dari browser. **Jarak harus dihitung di server.**
- Absen luar area hilang atau ditolak sehingga bukti foto dan lokasi lenyap.
- Absen luar area ikut terhitung hadir sebelum disetujui.

## Pendekatan yang dipertimbangkan
- **A (dipilih): simpan lalu setujui.** Bukti tetap ada dan cocok untuk tugas mendadak. Kekurangannya, penanggung jawab harus aktif menyetujui.
- **B: penugasan didaftarkan dulu.** Absen langsung valid, tapi tidak bisa menangani tugas mendadak.
- **C: Attendance Request bawaan HRMS.** Hampir tanpa kode, tapi swafoto dan lokasi hilang.

## Rancangan

**Settings (Inkasakti HR Settings, bagian "Lokasi kantor")**
- `office_latitude`, `office_longitude` (Float)
- `office_radius_m` (Int, default 350)
- `require_office_radius` (Check, default 1)
- `approval_notify_users` (Small Text, satu user per baris, default `Administrator`)

Jika `require_office_radius` mati atau koordinat 0/0, semua absen kamera berstatus "Di area kantor", sama seperti perilaku 1.1.0.

**Custom Field Employee Checkin** (semua read-only, prefix `ik_`)
- `ik_location_status`: Select "\nDi area kantor\nMenunggu persetujuan\nDisetujui\nDitolak". Tampil di list dan filter.
- `ik_distance_m`: Float.
- `ik_reason`: Select "\nPerjalanan dinas\nKerja lapangan".
- `ik_reason_note`: Small Text.
- `ik_approver`: Link User.
- `ik_reviewed_by`: Link User.
- `ik_reviewed_on`: Datetime.

**Server**
- `selfie/geo.py`: fungsi `distance_m(lat1, lon1, lat2, lon2)` (haversine, R = 6 371 000 m) dan `classify(settings, lat, lon) -> (status, distance|None)`.
- `api.start()` ikut mengembalikan `office: {lat, lon, radius}` atau `null`. Ini hanya untuk tampilan di HP.
- `api.submit(token, image, latitude, longitude, reason=None, note=None)`:
  - Server menghitung status dari koordinat.
  - Di luar area tanpa `reason` yang valid, atau tanpa `note`, ditolak dengan pesan "Pilih alasan dan isi keterangan".
  - Jika valid, checkin disimpan dengan status, jarak, alasan, approver, dan `skip_auto_attendance`. Setelah itu notifikasi dikirim.
- `selfie/approval.py`:
  - `approver_for(employee)`.
  - `notify_pending(doc)`.
  - `@frappe.whitelist(methods=["POST"]) review(name, decision)`, dengan `decision ∈ {"approve", "reject"}`. Hanya bisa dijalankan jika status saat ini "Menunggu persetujuan". Fungsi ini mengubah status dan `skip_auto_attendance`, mengisi `reviewed_by/on`, lalu memberi notifikasi ke karyawan.
- `rules.validate` tidak berubah. Klasifikasi lokasi ada di `submit`.

**HP (selfie_camera.js)**
- Oval kecil: `CIRCLE_RX 0.24`, `CIRCLE_RY 0.32`, `MIN_FACE_HEIGHT 0.20`. CSS `width:48%; height:64%`.
- Setelah GPS terbaca, baris lokasi menampilkan "Di area kantor · 120 m" atau "Di luar area kantor · 3,2 km".
- Jika di luar area atau GPS gagal, sebelum tombol **Kirim** muncul pilihan alasan (dua tombol: Perjalanan dinas / Kerja lapangan) dan kolom keterangan. Tombol Kirim aktif setelah keduanya terisi.
- Pesan sukses di luar area: "Absen terkirim, menunggu persetujuan atasan".

**Desk (`public/js/employee_checkin.js` via `doctype_js`)**
- Jika status "Menunggu persetujuan" dan user berhak, form menampilkan tombol Setujui dan Tolak (Tolak meminta konfirmasi), lalu memanggil `review`.
- Indikator warna status: hijau untuk di area/disetujui, kuning untuk menunggu, merah untuk ditolak.

## Keputusan saya (bisa dikoreksi)
- Label alasan: **Perjalanan dinas** dan **Kerja lapangan**, karena lebih umum dipahami daripada "tugas luar kota / penugasan lapangan".
- GPS mati atau ditolak dianggap di luar area: absen tetap bisa dikirim tapi wajib disetujui.
- Keterangan wajib diisi, maksimal 140 karakter.
- Absen yang disetujui setelah HRMS memproses kehadiran hari itu akan ikut terproses pada jalannya auto-attendance berikutnya, selama shift belum dikunci. Jika tidak, HR menandai kehadirannya manual.

## Untuk pembangun
- Penamaan fungsi internal, susunan test, dan teks pesan error selain yang disebut di atas.
