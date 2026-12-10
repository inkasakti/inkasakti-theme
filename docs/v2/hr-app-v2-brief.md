# Inkasakti HR v2 — brief UI dan fungsi app HR (`/hrms`)

Tanggal: 2026-12-10 · Status: **draf untuk diputuskan** · Versi target: 2.0.0

Referensi UI: [Hia – HR Management Mobile App (Figma)](https://www.figma.com/design/gagQF0lOWYTx0DExszTRKV/Hia---HR-Management-Mobile-App?node-id=86-2234).
Hia dipakai sebagai acuan **susunan layar dan alur**, bukan sebagai acuan warna atau font.

## Aturan yang tidak boleh dilanggar

1. **Warna dan font tetap dari design system Inkasakti.** Semua nilai tetap dari `public/css/tokens.css`
   (kuning `--ik-yellow`, hitam `--ik-black`, `--ik-night`, Archivo). Warna pastel ikon Hia (hijau, merah, oranye)
   dan font Hia **tidak** dipakai.
2. **Ikon boleh diganti.** Ikon garis baru boleh ditambahkan ke `js/icons.js`, dengan warna dari token
   (misalnya ikon `--ik-yellow-ink` di atas kotak `--ik-yellow-soft`).
3. **Tidak ada file inti Frappe, ERPNext, atau HRMS yang diubah.** Semua lewat app `inkasakti_theme`, di-push ke GitHub.
4. **Teks di layar memakai bahasa Indonesia** dan istilah perusahaan: Reimburse, Kasbon, Cuti, Absen.
5. Mode gelap tetap di luar cakupan. Layar Dark Mode di Hia tidak dipakai, karena warna gelap belum ada di design system.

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
| Profil | Data karyawan, perusahaan, gaji, kontak, pengaturan, keluar | Menu: akun, notifikasi, face verification, PIN, bahasa, mode gelap, perusahaan, struktur | **Ambil susunan menu.** Isinya: data saya, ganti password, PIN slip gaji, notifikasi, keluar. Tanpa bahasa (semua Indonesia) dan tanpa mode gelap |

### Menu beranda v2

Grid 4 × 2. Kolom terakhir "Lainnya" membuka sisanya.

| Baris 1 | Baris 2 |
|---|---|
| Cuti | Kalender |
| Reimburse | Koreksi absen |
| Kasbon | Tukar shift |
| Slip gaji | Lainnya (cuti pengganti, uang muka, nanti: lembur, resign, pengaduan) |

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

1. **Fase 1:** kerangka app, login, beranda, alur absen (memakai `inkasakti_theme.selfie.api`), aktivitas, profil, kasbon.
   Menu lain sementara membuka layar yang sama di `/hrms`.
2. **Fase 2:** cuti, reimburse, slip gaji (+ PIN), rekap, kalender, koreksi absen, tukar shift, persetujuan atasan.
3. **Fase 3:** alamat `/hrms` diarahkan ke app v2. Lalu lembur, resign, pengaduan, sesuai keputusan.

Yang perlu ditambahkan ke repo untuk B:
- Folder `frontend/` (Vite + Vue 3 + frappe-ui), dibangun ke `inkasakti_theme/public/hr/` saat `bench build`.
- Halaman `www/hr.html` sebagai pintu app, dan manifest PWA sendiri (ikon dan splash v1 dipakai lagi).
- `api/` per layar, misalnya `today()` untuk kartu beranda dan `activity()` untuk linimasa, dengan izin dicek di server.
- Tes: Python dengan stub seperti sekarang, Node untuk logika layar, dan cek tampilan di ukuran HP.

## Keputusan yang dibutuhkan

1. **Pendekatan:** B (saran), A, atau C?
2. **PIN slip gaji:** perlu? Kalau ya, PIN 6 angka disimpan sebagai hash di server, dan HR bisa mengatur ulang.
3. **Absen tim di beranda:** boleh dilihat atasan untuk anak buah langsung saja (saran), atau semua karyawan?
4. **Fase 2:** mana yang paling dibutuhkan: lembur, resign, atau pengaduan?
5. **Alamat app:** tetap `/hrms` (diarahkan di fase 3, saran) atau alamat baru, misalnya `/hr`?

## Di luar cakupan v2

Mode gelap, pengenalan wajah (mencocokkan orang), slide pengenalan, login dengan company URL, tambah acara di kalender,
dan perubahan warna atau font.
