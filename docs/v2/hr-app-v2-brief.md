# Inkasakti HR v2 — brief UI dan fungsi app HR (`/hrms`)

Tanggal: 2026-12-10 · Status: **fase 1 dan 2 selesai** (versi 2.1.0); app v2 dipakai semua karyawan · Versi target: 2.0.0

Referensi UI: [Hia – HR Management Mobile App (Figma)](https://www.figma.com/design/gagQF0lOWYTx0DExszTRKV/Hia---HR-Management-Mobile-App?node-id=86-2234).
Hia dipakai **hanya sebagai inspirasi layout dan fitur**, untuk semua app. Warna, font, dan aturan design system lainnya
tetap memakai design system Inkasakti yang sudah ada.

## Aturan yang tidak boleh dilanggar

1. **Warna dan font tetap dari design system Inkasakti.** Semua nilai tetap dari `public/css/tokens.css`
   (kuning `--ik-yellow`, hitam `--ik-black`, `--ik-night`, Archivo). Warna pastel ikon Hia (hijau, merah, oranye)
   dan font Hia **tidak** dipakai.
2. **Ikon boleh diganti.** Ikon garis baru boleh ditambahkan ke `js/icons.js`, dengan warna dari token
   (misalnya ikon `--ik-yellow-ink` di atas kotak `--ik-yellow-soft`).
3. **Tidak ada file inti Frappe, ERPNext, atau HRMS yang diubah.** Semua lewat app `inkasakti_theme`, di-push ke GitHub.
4. **Teks di layar memakai bahasa Indonesia** dan istilah perusahaan: Reimburse, Kasbon, Cuti, Absen.
5. **Mode gelap dibuat dari design system lama**, bukan dari warna Hia. Lihat [Mode gelap](#mode-gelap).

## Head to head: fitur sekarang vs Hia

Sekarang = HRMS v16 `/hrms` + Inkasakti Theme 1.4.1. Kolom **v2** berisi usulan.

| Area | Sekarang | Hia | v2 |
|---|---|---|---|
| Pengenalan (onboarding) | Tidak ada | 3 slide sebelum login | **Tidak dibuat.** Karyawan dibuatkan akun oleh HR, jadi slide tidak menambah apa-apa |
| Login | Email + password, lupa password, ganti password | Email + password, lupa password, "Sign in with company URL" | **Ubah tampilan saja.** Tanpa company URL karena hanya ada satu situs |
| Beranda: kartu hari ini | Panel check-in: jam absen terakhir dan satu tombol | Kartu "Today's overview": jam masuk dan jam pulang hari ini, dengan status | **Ambil dari Hia.** Masuk dan pulang berdampingan, status "Belum" atau "Selesai 07.58", plus status lokasi (menunggu persetujuan) |
| Beranda: menu | Daftar tautan (Quick Links), 7 baris | Grid ikon 4 × 2 | **Ambil grid dari Hia**, isinya fitur Inkasakti (lihat [Menu beranda](#menu-beranda-v2)) |
| Beranda: daftar | "Permintaan saya / Permintaan tim" (cuti, reimburse, shift, dll.) dengan Setujui/Tolak | "Attendance tracking": absen anggota tim hari ini | **Gabungkan.** Untuk atasan: "Perlu persetujuan" di atas, lalu absen tim hari ini. Untuk karyawan: permintaan saya |
| Navigasi bawah | 5 tab: Beranda, Absensi, Cuti, Pengeluaran, Gaji | 5 tab dengan tombol tengah besar: Home, Analytic, **Attend**, Activity, Profile | **Ambil dari Hia**: Beranda, Rekap, **Absen** (tombol tengah kuning), Aktivitas, Profil. Cuti, Reimburse, dan Gaji pindah ke grid menu |
| Absen | Swafoto langsung, deteksi satu wajah, radius 350 m, alasan dinas/lapangan, persetujuan atasan | Layar "Attendance check", lalu kamera dengan oval, lalu layar sukses | **Tetap pakai logika swafoto 1.2.** Tambah layar pembuka (jam sekarang, lokasi, tombol Mulai) dan layar sukses ("Anda sudah check-in, 07.58") |
| Pengenalan wajah | Bukan face recognition: memastikan satu wajah asli, bukan mencocokkan orang | "Face recognition" + "Face verification" di profil | **Tidak dibuat di v2.** Mencocokkan wajah butuh data biometrik dan persetujuan karyawan. Disebut terpisah bila nanti dibutuhkan |
| Aktivitas | Tidak ada satu daftar gabungan. Tiap fitur punya daftar sendiri | Satu linimasa per hari: absen, payroll, time off, dengan cari dan filter | **Ambil dari Hia.** Satu linimasa: absen, cuti, reimburse, kasbon, slip gaji, dengan filter jenis |
| Rekap (analytics) | Kalender absensi di tab Absensi | Hadir / tidak hadir / terlambat per bulan, persentase hadir mingguan, unduh KPI | **Ambil sebagian.** Angka hadir, tidak hadir, terlambat, dan sisa cuti per bulan dari Attendance. Grafik mingguan sederhana. KPI menunggu modul Appraisal dipakai |
| Slip gaji | Daftar slip per tahun, detail, unduh PDF | Detail slip (pendapatan, potongan, gaji bersih), unduh, **dikunci PIN** | **Ambil tampilan.** PIN slip gaji sebagai pilihan (lihat [Keputusan](#keputusan-yang-dibutuhkan)) |
| Cuti | Saldo cuti, ajukan cuti (jenis, tanggal, setengah hari, alasan), hari libur | "Time off": kategori berupa chip, tanggal, jam mulai dan selesai, keterangan, lampiran | **Ambil tampilan chip.** Tanpa jam, karena cuti di HRMS per hari atau setengah hari. Lampiran untuk surat dokter |
| Reimburse | Ada (dashboard, form, persetujuan) | Tidak ada | **Tetap ada**, tampilan disamakan dengan form Time off Hia |
| Kasbon | Ada (theme 1.4) | Tidak ada | **Tetap ada**, tampilan disamakan |
| Koreksi absen, tukar shift, cuti pengganti | Ada | Tidak ada | **Tetap ada**, masuk menu "Lainnya" |
| Lembur | Tidak ada di app HP (HRMS punya Overtime Slip di desk) | Menu "Overtime" | **Fase 2.** Perlu cek cara lembur dihitung di perusahaan |
| Resign | Tidak ada di app HP (desk: Employee Separation, Exit Interview) | Layar kosong, aturan resign, form tanggal + alasan + surat | **Fase 2.** Perlu DocType pengajuan resign yang menyambung ke Employee Separation |
| Konseling | Tidak ada (desk: Employee Grievance) | Menu "Counseling" | **Fase 2**, sebagai "Pengaduan" ke Employee Grievance |
| Kalender + acara | Daftar hari libur di dashboard Cuti | Kalender bulan, libur, agenda per jam, tambah acara | **Ambil kalender bulan** dengan hari libur dan cuti saya. Tambah acara: tidak, belum ada kebutuhan |
| Notifikasi | Ada (lonceng, push) | Lonceng di beranda | **Tetap**, lonceng pindah ke kepala beranda seperti Hia |
| Profil | Data karyawan, perusahaan, gaji, kontak, pengaturan, keluar | Menu: akun, notifikasi, face verification, PIN, bahasa, mode gelap, perusahaan, struktur | **Ambil susunan menu.** Isinya: data saya, ganti password, PIN slip gaji, notifikasi, keluar. Plus saklar mode gelap. Tanpa pilihan bahasa (semua Indonesia) |

### Menu beranda v2

Grid 4 × 2. Kolom terakhir "Lainnya" membuka sisanya.

| Baris 1 | Baris 2 |
|---|---|
| Cuti | Kalender |
| Reimburse | Koreksi absen |
| Kasbon | Tukar shift |
| Slip gaji | Lainnya (cuti pengganti) |

Urutan berdasarkan seberapa sering dipakai. Ubah bila data pemakaian berkata lain.

## Arah desain (dalam batas design system)

- **Satu yang diingat: tombol Absen kuning di tengah navigasi bawah.** Ini satu-satunya tombol kuning penuh di
  layar beranda, jadi absen selalu ditemukan dengan satu sentuhan. Elemen lain tenang: putih, garis `--ik-line`, teks hitam.
- **Kepala hitam (`--ik-night`)** dengan sudut bawah membulat, seperti v1 dan Hia. Motif lengkung Hia diganti dengan
  bentuk dari logo Inkasakti (huruf T), tipis, atau tidak ada sama sekali.
- **Kartu hari ini menimpa kepala hitam**, seperti Hia: tanggal, jam masuk, dan jam pulang dengan angka besar (Archivo, lebar `--ik-wide`).
- **Status memakai token yang sudah ada:** `--ik-success` untuk selesai/disetujui, `--ik-danger` untuk ditolak/terlambat,
  `--ik-yellow-soft` untuk menunggu. Tidak ada warna baru.
- **Ikon menu:** ikon garis 24 px, kotak 56 px `--ik-yellow-soft`, ikon `--ik-yellow-ink`. Satu gaya untuk semua ikon.
- Target sentuh minimal 44 px, fokus keyboard terlihat, kontras WCAG AA (tes `test_contrast.py` tetap berlaku).

Sketsa beranda:

```
┌───────────────────────────────────────┐
│ (foto) Staf Produksi        [lonceng] │  kepala --ik-night
│        Budi Santoso                   │
│ +------------------------------+      │  kartu putih menimpa kepala
│ | Rabu, 10 Desember 2026       |      │
│ | Masuk          Pulang        |      │
│ | 07.58          -             |      │
│ | Di area kantor Belum         |      │
│ +------------------------------+      │
│ [Cuti] [Reimburse] [Kasbon] [Slip]    │  grid 4 x 2
│ [Kalender] [Koreksi] [Shift] [...]    │
│ Perlu persetujuan       (atasan)      │
│ Absen tim hari ini      (atasan)      │
├───────────────────────────────────────┤
│ Beranda Rekap (ABSEN) Aktivitas Profil│  navigasi bawah, ABSEN = tombol kuning
└───────────────────────────────────────┘
```

## Mode gelap

Mode gelap memakai warna yang **sudah ada** di `tokens.css`. Tidak ada warna atau font baru.

| Peran | Mode terang | Mode gelap |
|---|---|---|
| Latar layar | `--ik-canvas` | `--ik-night` |
| Kartu, daftar | `--ik-surface` | `--ik-night-raised` |
| Teks utama | `--ik-text` | `--ik-text-on-dark` |
| Teks kedua | `--ik-text-muted` | `--ik-text-on-dark-muted` |
| Garis | `--ik-line` | `--ik-line-on-dark` |
| Aksi utama | `--ik-yellow` + teks `--ik-black` | sama, tidak berubah |
| Kepala layar | `--ik-night` | `--ik-black` (agar tetap terpisah dari latar) |

Aturan:
- Nilai mode gelap ditulis di `tokens.css` sebagai alias token yang ada, dalam satu blok `[data-theme="dark"]`.
  File lain tetap hanya memakai `var(--ik-…)`.
- Warna status (berhasil, ditolak, menunggu) di atas latar gelap dibuat dengan `color-mix` dari token yang ada,
  dan harus lulus kontras WCAG AA di `tests/test_contrast.py`.
- Pilihan tersimpan per pengguna (saklar di Profil). Bawaan mengikuti pengaturan HP.
- Berlaku untuk app HR v2. Desk ERPNext tetap memakai mode gelap standar Frappe, seperti v1, kecuali diputuskan lain.

## Pendekatan teknis

Layout Hia (grid, kartu menimpa kepala, tombol tengah) tidak bisa dibuat hanya dengan CSS di atas app HRMS,
karena susunan halaman HRMS ditentukan oleh komponen Vue-nya. Ada tiga cara:

| | A. Tambal app HRMS (cara v1) | B. App sendiri di theme | C. Campuran |
|---|---|---|---|
| Cara | CSS + script yang menimpa bagian layar HRMS (seperti swafoto dan kasbon) | App HP baru di `inkasakti_theme` (Vue + frappe-ui, sama seperti HRMS), memanggil API HRMS dan API theme | Beranda, absen, aktivitas, rekap di app sendiri; form cuti dan reimburse tetap di `/hrms` |
| Layout Hia | Sebagian; grid dan navigasi tengah rapuh | Penuh | Penuh di layar baru, beda gaya di form lama |
| Saat HRMS update | Bisa rusak (bergantung susunan HTML HRMS) | Aman selama API HRMS sama | Sebagian rusak |
| Ukuran kerja | Kecil per layar, tapi terus menambal | Besar di awal: form cuti, reimburse, slip gaji dibuat ulang | Sedang, tetapi dua app dengan dua navigasi |

**Saran: B, bertahap.** `/hrms` tetap hidup sampai v2 lengkap, jadi karyawan tidak pernah kehilangan fitur.

1. **Fase 1:** kerangka app, tampilan baru dan mode gelap, login, beranda (kartu hari ini, grid menu, navigasi),
   alur absen, notifikasi, profil, kasbon. Fitur 1–6, 9, 13, 14. Menu lain sementara membuka layar yang sama di `/hrms`.
2. **Fase 2:** cuti, reimburse, slip gaji + PIN, persetujuan atasan, absen tim, aktivitas, rekap, kalender,
   koreksi absen, tukar shift, cuti pengganti. Fitur 7, 8, 10–12, 15–21.
3. **Fase 3:** alamat `/hrms` diarahkan ke app v2.

Yang perlu ditambahkan ke repo untuk B:
- Folder `frontend/` (Vite + Vue 3 + frappe-ui), dibangun ke `inkasakti_theme/public/hr/` saat `bench build`.
- Halaman `www/hr.html` sebagai pintu app, dan manifest PWA sendiri (ikon dan splash v1 dipakai lagi).
- `api/` per layar, misalnya `today()` untuk kartu beranda dan `activity()` untuk linimasa, dengan izin dicek di server.
- Tes: Python dengan stub seperti sekarang, Node untuk logika layar, dan cek tampilan di ukuran HP.

## Rencana kerja

### Cara app v2 tampil di `/hrms`

- `inject.py` sudah mencegat setiap halaman `/hrms` (`after_request`). Di v2, bila pengguna memenuhi saklar
  di **Inkasakti HR Settings**, isi halaman diganti dengan pintu app v2. Pengguna lain tetap melihat app HRMS lama.
- Saklar: **App HR v2 untuk** = *Tidak ada* / *Penguji* (role `HR v2 Tester`) / *Semua karyawan*.
  Fase 1 dan 2 berjalan dengan *Penguji*. Fase 3 = pilih *Semua karyawan*. Kembali ke app lama = pilih *Tidak ada*,
  tanpa deploy.
- Alamat `/hr` tidak dipakai karena sudah dipakai HRMS untuk Roster.

### Build

- Kode sumber di `frontend/` (Vue 3 + frappe-ui + Vite, versi sama dengan HRMS v16).
- Hasil build **disimpan di repo** (`inkasakti_theme/public/hr/`), seperti `vendor/mediapipe`. Server tidak perlu
  Node atau `yarn`; pemasangan tetap `git pull`, `migrate`, `bench build`, `clear-cache`.
- Tes memastikan hasil build ada dan sesuai versi di `__init__.py`.

### Fase 1 (fitur 1–6, 9, 13, 14)

1. Kerangka: `frontend/`, router dengan base `/hrms`, saklar v2 di `inject.py` + Inkasakti HR Settings, manifest PWA lama.
2. Token: blok `[data-theme="dark"]` di `tokens.css`, tes kontras untuk pasangan warna mode gelap.
3. Ikon garis baru di satu file ikon untuk app v2.
4. Login + kepala layar + navigasi bawah (Beranda, Rekap, Absen, Aktivitas, Profil). Rekap dan Aktivitas tampil
   "segera hadir" sampai fase 2.
5. Beranda: kartu hari ini (API baru `inkasakti_theme.hr.api.today`), grid menu 4 × 2. Menu fase 2 membuka layar HRMS lama.
6. Absen: layar pembuka, kamera (logika `selfie_camera.js` dipindah tanpa mengubah aturan), layar sukses.
7. Kasbon: layar 1.4 dipindah ke app v2.
8. Notifikasi dan Profil (data saya, ganti password, saklar mode gelap, keluar).
9. Uji di HP dengan role `HR v2 Tester`, lalu rilis 2.0.0-fase1.

Fase 2 disusun rinci setelah fase 1 dipakai penguji.

## Fitur yang disetujui

Nomor sesuai daftar yang dipilih pemilik produk pada 2026-12-10.

| No | Fitur | Fase |
|---|---|---|
| 1 | Tampilan baru (layout Hia, design system Inkasakti, ikon garis baru) + mode gelap | 1 |
| 2 | Kartu hari ini: jam masuk dan pulang + status lokasi | 1 |
| 3 | Grid menu 4 × 2 | 1 |
| 4 | Navigasi bawah dengan tombol Absen di tengah | 1 |
| 5 | Absen swafoto + radius 350 m + persetujuan (logika 1.2 tetap) | 1 |
| 6 | Layar pembuka dan layar sukses absen | 1 |
| 7 | Cuti: ajukan, saldo, hari libur | 2 |
| 8 | Reimburse | 2 |
| 9 | Kasbon | 1 |
| 10 | Slip gaji: daftar, detail, unduh PDF | 2 |
| 11 | PIN slip gaji | 2 |
| 12 | Persetujuan atasan (cuti, reimburse, kasbon, absen luar area) | 2 |
| 13 | Notifikasi | 1 |
| 14 | Profil | 1 |
| 15 | Absen tim hari ini (role Manager) | 2 |
| 16 | Aktivitas: satu linimasa + filter | 2 |
| 17 | Rekap bulanan | 2 |
| 18 | Kalender bulan: hari libur + cuti saya | 2 |
| 19 | Koreksi absen | 2 |
| 20 | Tukar shift | 2 |
| 21 | Cuti pengganti | 2 |
| 22 | Uang muka (Employee Advance) | Tidak di app HP; sudah diganti Kasbon. Tetap ada di desk |

Ditunda: lembur, resign, konseling/pengaduan, unduh KPI, tambah acara, onboarding, login company URL,
pengenalan wajah, pilihan bahasa.

## Keputusan

1. **PIN slip gaji = tanggal lahir, format DDMMYY** dari kolom *Date of Birth* di Employee
   (contoh: lahir 24-04-1989, PIN `240489`). Tidak ada PIN yang disimpan terpisah; server membandingkan dengan data Employee.
   Salah 5 kali berturut-turut: slip dikunci 15 menit. Catatan: tanggal lahir mudah diketahui rekan kerja,
   jadi PIN ini penghalang ringan, bukan pengaman kuat.
2. **Absen tim dilihat oleh role `Manager`.** Role ini belum ada di situs, jadi dibuat lewat fixture di repo.
   Saat dipasang, role diberikan ke Claudya (HR-EMP-00001). Kalau manager berganti, HR cukup mencabut role dari orang lama
   dan memberikannya ke orang baru di User; kode tidak perlu diubah. Pemegang role melihat absen hari ini semua karyawan aktif.
3. **Pendekatan B:** app HP sendiri di `inkasakti_theme`. **Inti tetap HRMS**: data, DocType, aturan cuti, gaji,
   dan persetujuan tetap milik HRMS. Yang diganti hanya tampilan dan alur di HP.
4. **Alamat tetap `/hrms`.** Karyawan tidak perlu memasang ulang app di HP.

## Di luar cakupan v2

Fitur yang ditunda di atas, dan perubahan warna atau font.
