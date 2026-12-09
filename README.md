# Inkasakti Theme untuk ERPNext v16

Dikelola oleh **PT Inkasakti** · [inkasakti.co.id](https://inkasakti.co.id) · it@inkasakti.co.id

Design system Inkasakti (hitam dan kuning) untuk ERPNext v16: desk, beranda, menu samping, header modul, halaman login, app HR di HP (`/hrms`), serta POS, CRM, dan Helpdesk.

Theme ini adalah app Frappe biasa. **Tidak ada file inti Frappe, ERPNext, atau HRMS yang diubah**, jadi `bench update` aman. Theme bisa dicopot kapan saja.

| | |
|---|---|
| App | `inkasakti_theme` |
| Versi | lihat `inkasakti_theme/__init__.py` |
| Butuh | Frappe v16, ERPNext v16. HRMS, POS, CRM, Helpdesk opsional |
| Dark mode | tidak disentuh (tetap tampilan standar Frappe) |

## Pasang di server

Ambil backup dulu, lalu jalankan dari folder bench:

```bash
bench --site site1.local backup
bench get-app https://github.com/inkasakti/inkasakti-theme --branch main
bench --site site1.local install-app inkasakti_theme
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

## Update theme

```bash
cd apps/inkasakti_theme && git pull && cd ../..
bench build --app inkasakti_theme
bench --site site1.local clear-cache
bench restart
```

Update ERPNext seperti biasa (`bench update`). Setelah update besar, cek daftar di bagian **Cek setelah update**.

## Struktur

```
inkasakti_theme/
  hooks.py              memasang CSS/JS ke ERPNext
  inject.py             CSS ke POS/CRM/Helpdesk/HR app + nama dan ikon app HR
  brand.py              nama dan warna untuk Python
  translations/id.csv   terjemahan Indonesia
  public/
    css/tokens.css      ← SEMUA nilai warna, font, jarak, radius, bayangan
    css/frappe-map.css  variabel bawaan Frappe → token
    css/desk/           desk: dasar, sidebar, tombol & input, list & form, beranda, header modul
    css/web/login.css   halaman login
    css/spa/            POS, CRM, Helpdesk, app HR
    js/config.js        ← menu, shortcut, angka beranda, header modul, logo
    js/icons.js         ikon garis
    js/home.js          menggambar beranda dan menu samping
    js/modules.js       menggambar header modul
    brand/              logo (mark.svg, logo.png, logo-horizontal*.png)
    hrms/               ikon dan splash app HR (dibuat oleh scripts/make_icons.py)
docs/design-system.md   katalog token dan aturan pakai
docs/preview.html       contoh visual tanpa ERPNext
```

## Mengubah tampilan

- **Warna, font, radius, dan lain-lain**: ubah di `public/css/tokens.css` saja. File lain hanya memakai `var(--ik-…)`; tes akan gagal kalau ada kode warna ditulis di file lain.
- **Menu samping, shortcut, angka beranda, header modul**: ubah di `public/js/config.js`. Setiap item otomatis disembunyikan dari pengguna yang tidak punya izin.
- **Logo menu samping**: `BRAND.sidebar_logo` di `config.js`. Isi path gambar, atau `null` untuk menampilkan ikon T dan nama saja. Untuk mengganti logo, timpa file di `public/brand/`.
- **Ikon dan splash app HR**: setelah logo berubah, jalankan
  `python3 scripts/make_icons.py docs/brand/mark.svg inkasakti_theme/public/hrms`.
- **Teks baru**: tulis dalam bahasa Inggris di `config.js`/JS, lalu tambahkan terjemahannya di `translations/id.csv`.

Setelah mengubah file di `public/`, **naikkan versi** di `inkasakti_theme/__init__.py` (misalnya `1.0.0` → `1.0.1`). Versi itu dipakai sebagai kunci cache sehingga browser mengambil file baru.

## Tes

Tidak butuh ERPNext. Butuh Python 3 + Pillow dan Node 22:

```bash
python3 -m unittest discover -s tests -v
node --test tests/js/*.test.mjs
```

Tes memeriksa antara lain: tidak ada kode warna di luar token, kontras WCAG AA, teks hitam di atas kuning, semua file yang dipanggil `hooks.py` ada, ukuran ikon dan splash, injeksi app HR, terjemahan lengkap.

## Cek setelah update ERPNext

1. Beranda: sapaan, kartu angka, menu samping (layar ≥ 1100 px).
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
