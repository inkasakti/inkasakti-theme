# PRD: Inkasakti Design System untuk ERPNext v16

Status: **draf, menunggu persetujuan**
Tanggal: 2026-12-09
Repo: `inkasakti/inkasakti-theme` (fork dari `uiuxnick/fizmoh-theme`, MIT)
Server: ERPNext v16 di Proxmox (container `erpinkasa`), `erp.inkasakti.co.id`, bench site `site1.local`
Dokumen teknis pendamping: `2026-12-09-inkasakti-design-system-tdd.md`

## 1. Latar belakang dan alasan

PT Inkasakti memakai ERPNext v16 untuk penjualan, stok bahan baku (kain), pesanan custom, HR, absensi, dan payroll. Tampilan bawaan ERPNext netral dan tidak mencerminkan identitas perusahaan.

Inkasakti sudah punya logo dan panduan warna, yaitu **hitam dan kuning**, dengan kesan yang diinginkan **elegan**. Tujuannya membangun **design system Inkasakti dari nol** dan menerapkannya pertama kali di ERPNext. Dengan begitu, semua layar ERPNext terasa sebagai aplikasi milik Inkasakti dan perubahan tampilan ke depan cukup dilakukan di satu tempat.

Fork FizMoh dipakai hanya sebagai **kerangka teknis**, yaitu cara memasang CSS/JS ke ERPNext lewat `hooks.py` tanpa menyentuh file inti. Identitas visual FizMoh (biru, font Arab, nama dan logo FizMoh) tidak dipertahankan. Nama dan logo FizMoh juga memang tidak berlisensi untuk dipakai ulang (lihat `NOTICE.md`).

## 2. Pengguna dan perangkat

| Pengguna | Perangkat | Layar utama |
|---|---|---|
| Admin, staf penjualan, gudang, keuangan | Komputer (desk) | Beranda, sidebar, list, form, laporan, POS |
| Manajer (Claudya) | Komputer dan HP | Beranda dan ringkasan, persetujuan cuti |
| Karyawan (Role Profile "Karyawan") | HP (app Frappe HR / PWA `/hrms`) | Login, absensi, cuti, slip gaji |

*(Asumsi, belum dikonfirmasi: kedua kelompok sama penting dan dikerjakan bersamaan.)*

## 3. Tujuan

1. **Satu sumber token**: semua warna, tipografi, jarak, radius, dan bayangan didefinisikan sekali. Komponen hanya memakai token. Mengubah satu token mengubah seluruh ERPNext.
2. **Identitas Inkasakti utuh** di desk, halaman login, app HR mobile (nama, ikon, splash, warna), dan POS.
3. **Elegan**: dasar terang yang tenang, kuning dipakai hemat sebagai sorotan, hitam untuk penekanan, mengikuti referensi (aplikasi manajemen proyek karya Murat Ak di Dribbble).
4. **Aman saat update**: `bench update` untuk ERPNext/Frappe/HRMS tidak boleh merusak atau menimpa theme. Theme bisa dicopot kapan saja dengan `uninstall-app`.
5. **Mudah dirawat**: struktur folder jelas, konfigurasi menu dan angka beranda dipisah sebagai data, dan bisa diedit di VS Code tanpa membaca seluruh kode.

## 4. Bukan tujuan (v1)

- Mode gelap. Dark mode ERPNext tetap memakai warna standar Frappe.
- Mengubah alur kerja, DocType, field, atau logika bisnis ERPNext.
- Mengubah format cetak/PDF (Print Format). Itu proyek terpisah.
- Website company profile (`inkasakti.co.id` di Instatic). Token bisa dipakai ulang di sana nanti, tapi itu di luar v1.
- Aplikasi Android native/APK. Fitur APK dan absen GPS milik `fizmoh_hr` dihapus.
- Menarik update dari repo FizMoh asal setelah perombakan.

## 5. Anti-tujuan (gagal walau "jalan")

- Kuning menutupi layar sehingga terasa murahan atau melelahkan mata. Kuning tetap aksen.
- Teks tidak terbaca, misalnya teks putih di atas kuning atau kontras di bawah WCAG AA.
- Ada file inti Frappe/ERPNext yang diubah, atau theme rusak setiap kali `bench update`.
- Nilai warna ditulis langsung di banyak file lagi, sehingga design system hanya nama.
- Tampilan terlihat seperti template generik yang bisa milik perusahaan mana pun.

## 6. Identitas visual (yang sudah ditetapkan)

- **Logo**: figur "T" kuning dengan kepala bulat, teks "PT. INKASAKTI" hitam tebal dan renggang. File: `logo_erp.inkasakti.co.id.png` (532×532).
- **Warna inti** (diukur dari logo): kuning `#FFBA01`, hitam `#040001`.
- **Kesan**: elegan, tenang, tegas.
- **Referensi**: Pinterest pin 921478773754147743 (Murat Ak, Dribbble). Dasar abu terang, header atau kartu kuning untuk sorotan, kartu hitam untuk hal penting, sudut membulat, navigasi bulat kuning sebagai aksi utama.

## 7. Cakupan v1 (yang dikirim)

1. **Token dan fondasi**: palet, tipografi, skala jarak, radius, bayangan, fokus.
2. **Desk**: sidebar hitam dengan logo, menu aktif bertanda kuning, navbar, tombol, input, checkbox, list view, form, tab, dialog, laporan/datatable, workspace.
3. **Beranda**: sapaan, foto, chip jabatan dan departemen, shortcut, kartu angka (hitam, kuning, putih), grid aplikasi. Isi angka dan shortcut disesuaikan untuk Inkasakti.
4. **Header modul**: ringkasan angka di atas tiap workspace. Warna per modul tidak lagi pelangi; diseragamkan ke token.
5. **Login dan ganti password**: logo Inkasakti, kartu login elegan.
6. **App HR (PWA `/hrms`)**: nama "Inkasakti HR", ikon, splash screen, warna tema, tombol "Pasang aplikasi".
7. **POS, CRM, Helpdesk**: ikut token, hanya bila app-nya terpasang.
8. **Bahasa**: teks baru ditulis dalam bahasa Inggris lewat `__()` dan diberi terjemahan Indonesia, karena akun karyawan memakai bahasa Indonesia.

## 8. Kriteria sukses

- Tidak ada lagi kata "FizMoh"/"fizmoh" di UI, kecuali kredit lisensi di `LICENSE`/`NOTICE.md`.
- Semua warna di CSS komponen berasal dari token (`var(--ik-*)` atau variabel Frappe yang dipetakan ke token). Pengecualian dicatat.
- Semua pasangan teks dan latar lolos WCAG AA (4,5:1 teks biasa, 3:1 teks besar dan komponen UI), dibuktikan dengan skrip cek kontras.
- Fokus keyboard terlihat di semua elemen interaktif, dan `prefers-reduced-motion` dihormati.
- Pemasangan di server cukup dengan perintah standar bench (lihat TDD §9), tanpa langkah manual lain.
- Setelah `bench update` ERPNext, theme tetap tampil. Kalau ada yang bergeser, perbaikannya cukup di file CSS theme, bukan di ERPNext.
- Disetujui secara visual oleh pemilik (Anda) setelah dicoba di server.

## 9. Pertanyaan terbuka

1. Angka di beranda: usulan default ada di TDD §6.3 (pesanan penjualan aktif, stok kain, karyawan hadir hari ini, invoice belum lunas). Perlu konfirmasi apakah ini yang paling penting.
2. ~~Modul Manufaktur~~ **Terjawab:** dipakai (pesanan custom), jadi masuk menu samping dan header modul.
3. ~~Logo horizontal~~ **Terjawab:** dibuat oleh pemilik (`docs/brand/logo-horizontal.png`). Versi untuk latar gelap (`logo-horizontal-on-dark.png`) diturunkan dengan mengganti teks hitam jadi putih.
4. Apakah nama repo GitHub juga diganti jadi `inkasakti-theme`? Ini opsional dan dilakukan dari pengaturan repo GitHub.
