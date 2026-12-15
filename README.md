# Inkasakti Theme untuk ERPNext v16

Dikelola oleh **PT Inkasakti** · [inkasakti.co.id](https://inkasakti.co.id) · it@inkasakti.co.id

Design system Inkasakti (hitam dan kuning) untuk ERPNext v16: desk, beranda dan workspace Inkasakti, halaman login, app HR di HP (`/hrms`), serta POS, CRM, dan Helpdesk.

Theme ini adalah app Frappe biasa. **Tidak ada file inti Frappe, ERPNext, atau HRMS yang diubah**, jadi `bench update` aman. Theme bisa dicopot kapan saja.

| | |
|---|---|
| App | `inkasakti_theme` |
| Versi | lihat `inkasakti_theme/__init__.py` |
| Butuh | Frappe v16, ERPNext v16, Frappe HR v16. POS, CRM, Helpdesk opsional |
| Dark mode | ikut warna Inkasakti (latar hitam, kartu night) |

## Pasang di server

Ambil backup dulu, lalu jalankan dari folder bench:

```bash
bench --site site1.local backup
bench get-app https://github.com/inkasakti/inkasakti-theme --branch main
bench --site site1.local install-app inkasakti_theme
bench --site site1.local migrate
bench build --app inkasakti_theme
bench --site site1.local clear-cache
bench restart
```

Kalau dulu `fizmoh_theme` pernah dipasang, copot dulu sebelum langkah di atas:

```bash
bench --site site1.local uninstall-app fizmoh_theme
bench remove-app fizmoh_theme
```

Lalu muat ulang browser dengan `Ctrl+Shift+R` (`Cmd+Shift+R` di Mac).

## POS kasir (`/posapp`)

Terminal kasir ada di folder `terminal/` sebagai app Frappe terpisah (`easy_pos`), diadaptasi dari EasyPOS. Theme ini tidak berubah karenanya. Semua fitur EasyPOS ikut, kecuali pembayaran online (payment gateway). Cara pasang dan daftar fitur ada di [terminal/README.md](terminal/README.md).

### Biaya metode bayar & foto bukti transfer

Diatur di **Inkasakti POS Settings** (shortcut di workspace **Inkasakti**, atau cari di kolom pencarian). Ubah angka di tabel, simpan, selesai — tanpa ubah kode.

| Kolom | Arti |
|---|---|
| Wajib foto bukti transfer / Kenakan biaya metode bayar | Saklar utama kedua aturan |
| Akun Biaya | Akun tempat biaya dicatat (misalnya biaya administrasi bank). **Wajib diisi** bila ada biaya di atas 0% |
| Tabel Metode bayar | Per Mode of Payment: Wajib Foto Bukti, Biaya (%), Minimal Total (biaya hanya bila total belanja **di atas** nilai ini; 0 = selalu), Keterangan di struk |

Isi awal: QRIS 1%, Debit BCA 0%, Debit 0,1% di atas Rp5.000.000, Transfer BCA/BRI/Mandiri dan FIF Transfer wajib foto. Metode yang tidak ada di tabel: tanpa foto, tanpa biaya.

Di layar bayar `/posapp`, biaya tampil per baris dan menambah total tagihan; baris yang wajib foto punya tombol **📷 Foto Bukti** (kamera belakang, tanpa galeri) dan tombol **Complete Payment** terkunci sampai fotonya ada. Server menghitung ulang biaya dan menolak faktur tanpa foto, juga untuk transaksi offline. Foto tersimpan privat di faktur (baris pembayaran, kolom **Bukti Transfer**). Retur hanya mengembalikan nilai barang, biaya tidak ikut.

## Update theme

```bash
cd apps/inkasakti_theme && git pull && cd ../..
bench --site site1.local migrate
bench build --app inkasakti_theme
bench --site site1.local clear-cache
bench restart
```

Update ERPNext seperti biasa (`bench update`). Setelah update besar, cek daftar di bagian **Cek setelah update**.

## Absen swafoto

Check-in dan check-out dari app HR (`/hrms`) dan desk **wajib swafoto langsung dari kamera depan**. Tombol absen
di app HR membuka layar kamera Inkasakti; tidak ada pilihan foto dari galeri. Foto, jam server, dan GPS
tersimpan di Employee Checkin (kolom **Swafoto** dan **Sumber absen**: Kamera, Mesin, atau Manual).

Pengaturan di **Inkasakti HR Settings** (cari di kolom pencarian):

| Pengaturan | Default | Arti |
|---|---|---|
| Wajib swafoto | aktif | Absen dari app dan desk harus lewat kamera |
| Kecualikan absen dari mesin | aktif | Data mesin fingerprint (ada Device ID) diterima tanpa foto |
| Kecualikan input/upload manual | aktif | Input form dan Data Import oleh HR diterima tanpa foto |
| Peran HR | System Manager, HR Manager | Pilih dari daftar Role. Yang boleh memakai dua pengecualian di atas. **User mesin fingerprint harus punya salah satu peran ini.** |
| Simpan foto (hari) | 30 | Foto dihapus otomatis tiap hari setelah sekian hari; catatan absen tetap ada |

Catatan:
- Kamera di browser hanya jalan di **HTTPS** (situs sudah HTTPS lewat Cloudflare Tunnel).
- Panduan wajah (MediaPipe, sekitar 18 MB) diunduh sekali saat kamera pertama kali dibuka, lalu disimpan browser. Kalau gagal
  dimuat (sinyal lemah), setelah 10 detik muncul tombol **Ambil foto**: foto tetap langsung dari kamera.
- Sistem memastikan ada satu wajah asli di depan kamera, **bukan** mencocokkan siapa orangnya (bukan face recognition).
- Foto yang persis sama dengan foto sebelumnya ditolak.
- Setelah memasang atau memperbarui theme ini, jalankan `bench --site site1.local migrate` agar pengaturan dan kolom baru dibuat.
- Coba hapus foto lama sekarang: `bench --site site1.local execute inkasakti_theme.selfie.retention.purge`.

### Radius kantor dan persetujuan

Absen kamera dicek jaraknya ke kantor. Jarak dihitung di server dari GPS HP, jadi tidak bisa diakali dari browser.

- **Di area kantor** (≤ 350 m): langsung dihitung hadir.
- **Di luar area kantor**, atau GPS mati: karyawan memilih **Perjalanan dinas** atau **Kerja lapangan** dan menulis
  keterangan singkat. Absen tersimpan dengan status **Menunggu persetujuan** dan belum dihitung hadir.
- Penanggung jawab (atasan di kolom *Reports to*; kalau kosong, *Leave Approver*) dan penerima tambahan
  (default Administrator) mendapat notifikasi. Mereka membuka absen itu lalu menekan **Setujui** atau **Tolak**.
  HR Manager dan System Manager juga boleh memutuskan. Karyawan diberi tahu hasilnya.
- **Disetujui**: dihitung hadir. **Ditolak**: tidak dihitung.
- Absen dari mesin dan input manual HR tidak dicek radiusnya.

Pengaturannya ada di bagian **Lokasi kantor** pada Inkasakti HR Settings:

| Pengaturan | Default | Arti |
|---|---|---|
| Wajib di area kantor | aktif | Matikan untuk menerima absen kamera dari mana saja |
| Lokasi kantor | Kantor Inkasakti | Link ke **Shift Location** (HRMS). Latitude, Longitude, dan *Checkin Radius* diisi di sana. Kosong: -2.559865 / 140.714109, 350 m |
| Penerima notifikasi tambahan | Administrator | Pilih dari daftar User; ikut diberi tahu dan boleh menyetujui |

Migrate 3.1.0 membuat Shift Location **Kantor Inkasakti** dari koordinat dan radius lama, lalu memindahkan peran HR dan
penerima notifikasi ke daftar pilihan.

Cari absen yang menunggu: Employee Checkin → filter **Status lokasi** = Menunggu persetujuan.

## Kasbon

Pinjaman karyawan yang dicicil dari gaji. Cari **Kasbon** di kolom pencarian, atau buka modul Payroll.

1. Karyawan atau HR membuat Kasbon: jumlah, **dicicil berapa kali** (1–36), **mulai potong gaji**, dan keperluan.
   Jadwal cicilan dibuat otomatis (contoh: Rp8.000.000 × 8 = Rp1.000.000 per bulan; sisa pembulatan masuk cicilan terakhir).
2. Penyetuju diisi otomatis (*Expense Approver* karyawan, sama seperti reimburse; kalau kosong, atasan di *Reports to*,
   lalu *Leave Approver*) dan mendapat notifikasi.
   Atasan, HR Manager, HR User, atau System Manager memilih **Disetujui** atau **Ditolak**, lalu **Submit**.
   Karyawan tidak bisa menyetujui kasbonnya sendiri. Karyawan diberi tahu hasilnya.
3. Saat disetujui:
   - **Kalau karyawan punya Salary Structure Assignment**: tiap cicilan dibuat sebagai *Additional Salary* dengan komponen
     potongan **Kasbon** (dibuat otomatis bila belum ada). Saat slip gaji disubmit, cicilan tercentang **Sudah dipotong**.
   - **Kalau gaji masih dihitung di luar ERPNext**: tidak ada potongan otomatis. HR mencentang **Sudah dipotong** di tiap
     cicilan setelah gaji dipotong.
4. **Sisa kasbon** dan **Status cicilan** (Belum lunas / Lunas) dihitung otomatis.

Catatan:
- Kasbon yang sudah mulai dipotong tidak bisa dibatalkan.
- Periode slip gaji di ERPNext harus memuat tanggal 28 bulan itu (bawaan Monthly: tanggal 1 sampai akhir bulan sudah cocok).
- Atur akun (Accounts) komponen gaji **Kasbon** per perusahaan sebelum menjalankan Payroll Entry.
- **Di app HR (`/hrms`)**: menu *Kasbon* membuka layar Kasbon:
  ajukan kasbon, lihat kasbon sendiri dan sisanya, dan (bagi atasan/HR) **Setujui** atau **Tolak** kasbon tim.
  Cicilan dipotong di **gajian tanggal 28** mulai bulan yang dipilih (`PAYDAY` di `kasbon/api.py` dan `js/kasbon.js`). Uang muka (Employee Advance) tetap bisa dibuat dari desk.

## Struktur

```
inkasakti_theme/
  hooks.py              memasang CSS/JS ke ERPNext
  inject.py             CSS ke POS/CRM/Helpdesk/HR app + nama dan ikon app HR
  brand.py              nama dan warna untuk Python
  translations/id.csv   terjemahan Indonesia
  selfie/               absen swafoto: pengaturan, aturan, API kamera, radius kantor, persetujuan, hapus foto lama
  kasbon/               kasbon: jadwal cicilan, centang lunas dari slip gaji
  inkasakti_theme/doctype/  Inkasakti HR Settings, Kasbon, Kasbon Cicilan
  fixtures/             kolom tambahan di Employee Checkin
  inkasakti_theme/workspace/inkasakti/   ← workspace Inkasakti: angka, shortcut, menu
  inkasakti_theme/number_card/           ← angka (Number Card standar)
  desk/workspaces.json  ← angka dan shortcut yang ditambahkan ke workspace modul (Leaves, Stock, ...)
  public/
    css/tokens.css      ← SEMUA nilai warna, font, jarak, radius, bayangan
    css/frappe-map.css  variabel bawaan Frappe → token
    css/desk/           desk: dasar, sidebar, tombol & input, list & form, beranda
    css/web/login.css   halaman login
    css/spa/            POS, CRM, Helpdesk, app HR
    js/home.js          sapaan di beranda, tautan ke workspace Inkasakti
    brand/              logo (mark.svg, logo.png, logo-horizontal*.png)
    hrms/               ikon dan splash app HR (dibuat oleh scripts/make_icons.py)
    js/selfie_*.js      layar kamera swafoto di app HR
    js/kasbon.js        layar kasbon di app HR
    vendor/mediapipe/   deteksi wajah (Apache-2.0)
docs/design-system.md   katalog token dan aturan pakai
docs/preview.html       contoh visual tanpa ERPNext
```

## Mengubah tampilan

- **Warna, font, radius, dan lain-lain**: ubah di `public/css/tokens.css` saja. File lain hanya memakai `var(--ik-…)`; tes akan gagal kalau ada kode warna ditulis di file lain.
- **Angka, shortcut, dan menu**: semuanya bawaan Frappe. Beranda punya tautan ke workspace **Inkasakti**
  (`/desk/inkasakti`) berisi Number Card, shortcut, dan kartu menu. Ubah lewat tombol *Edit* di workspace itu
  (developer mode menyimpan ke `inkasakti_theme/workspace/inkasakti/`). Angka dan shortcut di workspace modul
  (Leaves, Stock, Selling, ...) diatur di `inkasakti_theme/desk/workspaces.json` dan dipasang ulang setiap
  `bench migrate`, karena ERPNext dan HRMS menimpa workspace mereka saat update. Frappe menyembunyikan angka dan
  shortcut dari pengguna yang tidak punya izin.
- **Logo**: timpa file di `public/brand/`.
- **Ikon dan splash app HR**: setelah logo berubah, jalankan
  `python3 scripts/make_icons.py docs/brand/mark.svg inkasakti_theme/public/hrms`.
- **Teks baru**: tulis dalam bahasa Inggris di JS, Number Card, atau workspace, lalu tambahkan terjemahannya di `translations/id.csv`.

Setelah mengubah file di `public/`, **naikkan versi** di `inkasakti_theme/__init__.py` (misalnya `1.0.0` → `1.0.1`). Versi itu dipakai sebagai kunci cache sehingga browser mengambil file baru.

## Tes

Tidak butuh ERPNext. Butuh Python 3 + Pillow dan Node 22:

```bash
python3 -m unittest discover -s tests -v
node --test tests/js/*.test.mjs
```

Tes memeriksa antara lain: tidak ada kode warna di luar token, kontras WCAG AA, teks hitam di atas kuning, semua file yang dipanggil `hooks.py` ada, ukuran ikon dan splash, injeksi app HR, terjemahan lengkap.

## Cek setelah update ERPNext

1. Beranda: sapaan dan tautan *Ringkasan dan menu*; workspace Inkasakti dan angka di workspace modul (Leaves, Stock, ...).
2. List Sales Order, form Item, laporan Stock Balance, dialog.
3. Tombol utama kuning dengan teks hitam.
4. Login dan logout, ganti password.
5. `/hrms` di HP: halaman masuk, nama dan ikon saat "Tambah ke Layar Utama".
6. Tab di keyboard: fokus terlihat.
7. Dark mode (avatar → Toggle theme): kembali ke tampilan standar Frappe.

Kalau ada yang bergeser, perbaiki di repo ini, bukan di ERPNext.

## Copot

```bash
bench --site site1.local uninstall-app inkasakti_theme
```

## Lisensi

© 2026 PT Inkasakti.

- **Kode**: MIT (lihat `LICENSE`). Sebagian kode awal berasal dari proyek pihak ketiga berlisensi MIT; pemberitahuan hak ciptanya wajib tetap ada di `LICENSE` dan `NOTICE.md`.
- **Nama, logo, dan gambar brand PT Inkasakti**: milik PT Inkasakti, tidak termasuk lisensi MIT.
- **Font Archivo**: SIL Open Font License.

Rincian lengkap ada di `NOTICE.md`.

## App HR

App HP di `/hrms` untuk semua user yang sudah masuk. Inti tetap HRMS: data, DocType, dan aturan cuti, gaji, dan
persetujuan tidak berubah. Halaman masuk tetap halaman HRMS (bisa memakai email, username, atau nomor HP); setelah
masuk, app HR Inkasakti yang tampil. Sejak 3.1.0 tidak ada lagi saklar ke app HRMS lama.
- **Layar:** beranda, absen swafoto, rekap & kalender, aktivitas, profil + mode gelap, notifikasi, cuti, reimburse
  (dengan foto struk), kasbon, slip gaji (PIN), koreksi absen, tukar shift, cuti pengganti, persetujuan, absen tim.
- **PIN slip gaji:** tanggal lahir karyawan (DDMMYY). Salah 5 kali, terkunci 15 menit. Slip terbuka 10 menit.
- **Persetujuan:** penyetuju = isian penyetuju HRMS di data karyawan (Leave/Expense/Shift Request Approver), kalau
  kosong atasan (`reports_to`). HR Manager, HR User, dan System Manager bisa memutuskan semua pengajuan.
- **Absen tim:** atasan melihat karyawan di bawahnya menurut *Reports to* di data Employee (termasuk bawahan dari
  bawahan). HR Manager, HR User, dan System Manager melihat semua karyawan. Tidak perlu role khusus.
- **Telat:** mengikuti shift yang HRMS catat di tiap check-in (Shift Assignment, lalu Default Shift) ditambah
  *Late Entry Grace Period* di Shift Type, sama dengan aturan HRMS. Aktifkan *Auto Attendance* di Shift Type agar
  HRMS juga membuat Attendance dari check-in.
- **Cuti pengganti:** karyawan yang bekerja di hari libur mendapat jatah cuti pengganti setelah disetujui. Butuh
  Holiday List dan Leave Type dengan *Is Compensatory*.
- **Tanpa build di server:** Vue dimuat dari `public/vendor/vue`; kode app ada di `public/hr/`.
- Kode: `inkasakti_theme/hr/` (halaman dan API), `public/hr/` (app), `public/css/hr/app.css`,
  `public/js/hrms_login.js` (halaman masuk HRMS).
