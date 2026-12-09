# TDD: Inkasakti Design System untuk ERPNext v16

Status: **draf, menunggu persetujuan**
Tanggal: 2026-12-09
Pasangan: `2026-12-09-inkasakti-design-system-prd.md`
Acuan web modern: skill *frontend-design* dan Front-End Checklist (CSS custom properties, color contrast, focus, reduced motion, cascade layers, container queries).

## 1. Kondisi saat ini (fork FizMoh v1.1.0, commit `cf3ba07`)

| Bagian | Isi | Catatan |
|---|---|---|
| `hooks.py` | `app_include_css/js`, `web_include_css`, `app_logo_url`, `website_context`, `after_request` | Integrasi murni lewat hooks, tidak ada override file inti. **Pola ini dipertahankan.** |
| `inject.py` | Menyisipkan CSS ke SPA (`/pos`, `/crm`, `/helpdesk`, `/hrms`) lewat `after_request`, dan mengganti nama, ikon, splash, serta manifest app HR | Pola bagus (bertahan saat HRMS di-update). Nama dan warna di-hardcode. |
| `public/css/*.css` (9 file, sekitar 650 baris) | Menimpa variabel CSS Frappe (`--primary`, `--bg-color`, `--border-color`, ...) di bawah `html:not([data-theme="dark"])` | Bagus, tapi **sekitar 210 nilai hex ditulis langsung** di luar token `--fz-*`. |
| `public/js/home.js` | Beranda: sapaan, kartu angka, shortcut, sidebar kustom, fitur `fizmoh_hr` (APK, absen GPS) | Konfigurasi menu bercampur dengan logika. Fitur `fizmoh_hr` dan kafe tidak relevan. |
| `public/js/modules.js` | Header modul dengan `CONFIG` JSON besar, **warna berbeda per modul** | Konfigurasi perlu dipisah. Warna diganti token. |
| `public/fonts` | IBM Plex Sans Arabic dan Plus Jakarta Sans | Diganti. |
| `public/hrms/*` | Ikon dan sekitar 26 splash iOS | Dibuat ulang dari logo Inkasakti. |

## 2. Pendekatan

Dipilih dari tiga opsi yang dibahas:

| | Pendekatan | Trade-off | Keputusan |
|---|---|---|---|
| A | Cat ulang di dalam `fizmoh_theme` (ganti variabel dan logo) | Cepat dan bisa tarik update FizMoh, tapi hex tetap berserakan dan nama fizmoh tetap ada | Ditolak |
| **B** | **Rombak fork jadi app `inkasakti_theme` berbasis token** | Terstruktur dan aman saat update; tidak bisa lagi menarik update FizMoh otomatis | **Dipilih pemilik** |
| C | App baru dari nol (`bench new-app`) | Paling bersih, tapi login dan PWA HR harus ditulis ulang; hasil akhir mirip B | Ditolak |

## 3. Prinsip teknis

1. **Hooks only.** Tidak ada perubahan di `apps/frappe`, `apps/erpnext`, atau `apps/hrms`. Tidak ada monkey-patch Python. Tidak ada override DocType atau Custom Field.
2. **Token → peta Frappe → komponen.** Lapisan 1 berisi token Inkasakti (`--ik-*`). Lapisan 2 memetakan variabel CSS bawaan Frappe ke token. Lapisan 3 menata komponen, hanya bila variabel Frappe tidak cukup. Sebagian besar tampilan berubah lewat lapisan 2, yang paling tahan update karena Frappe sendiri memakai variabel itu.
3. **Hex hanya boleh ada di `tokens.css`.** Pemeriksaan otomatis (§8) menggagalkan build kalau ada hex di file lain.
4. **Selector dangkal dan class stabil.** Hindari rantai selector panjang dan `:nth-child` pada markup Frappe. `!important` hanya untuk melawan inline style Frappe, dan setiap pemakaiannya diberi komentar alasannya.
5. **Gagal dengan aman.** JS dibungkus `try/catch` dan tidak pernah memblokir halaman, seperti `inject.py` sekarang. Kalau elemen Frappe tidak ditemukan, fitur theme dilewati diam-diam.
6. **Light mode saja.** Semua override desk tetap di bawah `html:not([data-theme="dark"])`, jadi dark mode jatuh ke default Frappe.

**Catatan tentang cascade layers (`@layer`):** tidak dipakai untuk override. CSS Frappe tidak memakai layer, dan gaya tanpa layer selalu menang atas gaya ber-layer. Membungkus override kita dalam `@layer` justru membuatnya kalah. Urutan file di `hooks.py` dipakai sebagai urutan kaskade.

## 4. Struktur repo baru

```
fizmoh-theme/                      (nama repo GitHub boleh diganti jadi inkasakti-theme)
├── pyproject.toml                 name = "inkasakti_theme"
├── LICENSE                        MIT: hak cipta FizMoh tetap + tambahan Inkasakti
├── NOTICE.md                      kredit fork + aset brand Inkasakti tidak berlisensi MIT
├── README.md                      cara pasang, update, dan ubah token (Bahasa Indonesia)
├── docs/
│   ├── superpowers/specs/         PRD + TDD ini
│   └── design-system.md           katalog token dan aturan pemakaian
├── scripts/
│   ├── check_tokens.py            gagal jika ada hex di luar tokens.css
│   ├── check_contrast.py          cek pasangan warna token terhadap WCAG AA
│   └── make_icons.py              membuat ikon PWA dan splash dari logo master
└── inkasakti_theme/
    ├── __init__.py                __version__ = "1.0.0"
    ├── hooks.py
    ├── inject.py                  SPA + branding app HR (konstanta dari brand.py)
    ├── brand.py                   NAME, HR_NAME, THEME_COLOR, ... (satu tempat untuk Python)
    ├── modules.txt, patches.txt
    ├── translations/id.csv        terjemahan teks theme
    └── public/
        ├── brand/                 mark.svg, logo.png, logo-horizontal.png, logo-horizontal-on-dark.png (dari docs/brand)
        ├── fonts/                 Archivo variable (woff2) + OFL.txt
        ├── css/
        │   ├── tokens.css         LAPISAN 1: semua nilai mentah (--ik-*)
        │   ├── frappe-map.css     LAPISAN 2: variabel Frappe → token (desk)
        │   ├── desk/
        │   │   ├── base.css       tipografi, fokus, seleksi, reduced motion
        │   │   ├── sidebar.css
        │   │   ├── controls.css   tombol, input, checkbox, tab, dialog
        │   │   ├── list-form.css  list view, form, datatable, laporan
        │   │   ├── home.css       beranda
        │   │   └── modules.css    header modul
        │   ├── web/login.css      halaman login + update-password
        │   └── spa/
        │       ├── spa.css        token + peta untuk app SPA (frappe-ui)
        │       ├── hrms.css
        │       └── pos.css
        ├── js/
        │   ├── config.js          LAPISAN DATA: MENU, SHORTCUTS, FIGURES, MODULES
        │   ├── icons.js           path ikon SVG
        │   ├── home.js            render beranda + sidebar (tanpa data hardcode)
        │   ├── modules.js         render header modul
        │   └── hrms_install.js    tombol "Pasang aplikasi"
        └── hrms/                  manifest.webmanifest, ikon, splash (hasil make_icons.py)
```

**Penggantian nama app** (`fizmoh_theme` → `inkasakti_theme`) meliputi nama folder paket, `app_name`, path aset `/assets/inkasakti_theme`, import di `inject.py`, `pyproject.toml`, dan prefix class CSS `fz-` → `ik-`. Karena ini app baru di mata bench, `fizmoh_theme` tidak boleh terpasang bersamaan (lihat §9).

## 5. Token (lapisan 1)

Nama berprefix `--ik-`. Nilai di bawah adalah **usulan awal**; kontras sudah dihitung.

### 5.1 Warna

| Token | Nilai | Peran |
|---|---|---|
| `--ik-yellow` | `#FFBA01` | Kuning brand (dari logo). Tombol utama, penanda aktif, sorotan |
| `--ik-yellow-strong` | `color-mix(in oklch, var(--ik-yellow), black 12%)` | Hover/tekan tombol kuning |
| `--ik-yellow-soft` | `#FFF3CC` | Latar baris terpilih, chip, highlight lembut |
| `--ik-yellow-ink` | `#8A6400` | Kuning untuk **teks/ikon** di atas terang (5,4:1 di putih) |
| `--ik-black` | `#040001` | Hitam brand (dari logo). Teks utama, kartu penekanan |
| `--ik-night` | `#16150F` | Permukaan gelap: sidebar, kartu hitam (sedikit hangat, senada kuning) |
| `--ik-canvas` | `#F4F4F2` | Latar halaman (abu hangat netral, bukan krem) |
| `--ik-surface` | `#FFFFFF` | Kartu, form, dialog |
| `--ik-text` | `#040001` | Teks (19:1 di canvas) |
| `--ik-text-muted` | `#5E5B55` | Teks sekunder (6,1:1 di canvas) |
| `--ik-text-on-dark` | `#FFFFFF` | Teks di night (18:1) |
| `--ik-text-on-dark-muted` | `#A9A59C` | Teks sekunder di night (7,5:1) |
| `--ik-line` | `#DEDCD6` | Garis pemisah dekoratif |
| `--ik-field-line` | `#8C887F` | Tepi input dan checkbox (3,5:1, memenuhi WCAG 1.4.11) |
| `--ik-success` / `--ik-danger` / `--ik-info` | ditetapkan saat implementasi, wajib lolos `check_contrast.py` | Status. Tidak memakai kuning, supaya "kuning = brand" tidak tertukar dengan "kuning = peringatan" |
| `--ik-focus` | `0 0 0 3px var(--ik-surface), 0 0 0 5px var(--ik-black)` | Cincin fokus dua lapis, terlihat di latar terang maupun kuning |

**Aturan pakai kuning:**
- Teks di atas kuning **selalu hitam** (12,2:1). Putih di atas kuning hanya 1,7:1, jadi **dilarang**.
- Kuning sebagai latar luas hanya untuk satu elemen utama per layar, misalnya kartu sorotan atau tombol aksi utama.
- Teks atau ikon kuning di atas putih memakai `--ik-yellow-ink`, bukan `--ik-yellow`.

### 5.2 Tipografi

- **Keluarga: Archivo** (variable, sumbu `wght` 100–900 dan `wdth` 62–125, SIL OFL). Self-host sebagai woff2 subset Latin dan Latin-ext.
  - Judul: Archivo **lebar** (`font-stretch: 112%`, weight 700). Ini menggemakan huruf "PT. INKASAKTI" di logo yang tebal dan renggang.
  - Isi dan UI: Archivo normal (`100%`, weight 400/500/600).
  - Angka: `font-variant-numeric: tabular-nums` di list, datatable, dan kartu angka.
  - Alasan: satu keluarga dengan dua lebar cukup memberi karakter tanpa font kedua. Inter (default ERPNext) dan Plus Jakarta (FizMoh) sengaja dihindari supaya tidak terasa generik.
- **Skala** (rasio sekitar 1,2, basis 14px mengikuti kepadatan ERPNext): 12 / 13 / 14 / 16 / 20 / 24 / 32 px sebagai `--ik-text-xs` sampai `--ik-text-3xl`.
- Tidak ada label ALL CAPS. Gunakan *sentence case*.

### 5.3 Ruang, bentuk, bayangan, gerak

- Jarak: kelipatan 4px, `--ik-space-1` (4) sampai `--ik-space-8` (48).
- Radius bertingkat sesuai hierarki, tidak seragam: `--ik-radius-sm` 8px (input, tombol), `--ik-radius-md` 14px (kartu, dialog), `--ik-radius-lg` 22px (kartu sorotan beranda), `--ik-radius-pill` 999px (chip, tombol bulat).
- Bayangan: `--ik-shadow-1` (kartu, sangat halus), `--ik-shadow-2` (dropdown, dialog), keduanya berbasis `--ik-black` dengan alpha rendah.
- Gerak: `--ik-ease`, `--ik-dur-fast` 120ms, `--ik-dur` 200ms. Dipakai hanya untuk respons aksi (buka menu, hover tombol). Semuanya dimatikan di `@media (prefers-reduced-motion: reduce)`.

### 5.4 Elemen khas (satu-satunya "keberanian")

**Penanda "pilar"**, diambil dari figur T di logo: batang vertikal kuning 3px dengan titik bulat kecil di atasnya. Dipakai sebagai penanda menu aktif di sidebar dan penanda tab aktif. Selain itu semua elemen tenang dan disiplin.

## 6. Komponen

### 6.1 Peta variabel Frappe (lapisan 2, `frappe-map.css`)

Memetakan variabel yang sudah dipakai FizMoh, sehingga sebagian besar UI ikut berubah tanpa selector khusus:

`--primary`, `--primary-color`, `--brand-color`, `--btn-primary`, `--bg-color`, `--subtle-accent`, `--highlight-color`, `--border-color`, `--table-border-color`, `--text-color`, `--heading-color`, `--control-bg`, `--btn-default-bg`, `--btn-default-hover-bg`, `--date-active-bg`, `--date-active-text`, `--checkbox-gradient`, `--checkbox-focus-shadow`, `--card-shadow`, `--modal-shadow`, `--font-stack`, plus variabel sidebar (`--surface-menu-bar`, `--sidebar-active-color`, `--ink-gray-*` di dalam `.body-sidebar`).

**Catatan penting:** tombol primer Frappe memakai teks putih. Karena latar primer jadi kuning, warna teks tombol primer **harus** dipaksa hitam (`--btn-primary-text`/selector `.btn-primary`). Ini diuji khusus.

### 6.2 Desk

- **Sidebar**: latar `--ik-night`. logo horizontal dari pemilik versi teks putih (`logo-horizontal-on-dark.png`, diatur di `BRAND.sidebar_logo`), item teks `--ik-text-on-dark-muted`, aktif `--ik-text-on-dark` dengan penanda pilar.
- **Navbar**: putih, garis bawah `--ik-line`, kolom cari ber-radius pill.
- **List/form**: kartu putih di atas canvas. Baris terpilih `--ik-yellow-soft`. Header kolom pakai teks muted, bukan caps.
- **Dialog**: radius md, `--ik-shadow-2`.

### 6.3 Beranda dan konfigurasi (lapisan data, `config.js`)

Seluruh isi beranda, sidebar kustom, dan header modul dibaca dari `config.js`. Mengubah menu atau angka hanya perlu mengedit file ini. Setiap item tetap disaring dengan izin pengguna (`frappe.model.can_read/can_create`) dan keberadaan app (`frappe.boot.versions`), seperti sekarang.

Default yang diusulkan (*keputusan builder, menunggu konfirmasi, PRD §9*):

- **Kartu angka** (urutan = penekanan): 1) Pesanan penjualan aktif (**kartu kuning**), 2) Work order yang sedang berjalan (**kartu hitam**; diganti dari "stok kain" karena tidak bisa dihitung dengan `frappe.db.count`), 3) Karyawan hadir hari ini (putih), 4) Invoice penjualan belum lunas (putih).
- **Shortcut**: Pesanan penjualan baru, Invoice baru, Stock entry, Karyawan baru, Ajukan cuti.
- **Menu samping**: Penjualan, Pembelian, Stok, Manufaktur (BOM, Work Order, Job Card; dikonfirmasi dipakai), Karyawan dan absensi, Payroll, Akuntansi, Laporan, Pengaturan.
- **Dihapus**: Document gallery, Gratuity, WPS salary file (khusus Oman), Cafe/kitchen, fitur `fizmoh_hr` (APK, absen GPS).
- **Header modul**: satu gaya untuk semua modul, tanpa warna per modul. Ikon modul memakai `--ik-yellow-ink` di lingkaran `--ik-yellow-soft`.

### 6.4 Login (`web/login.css`)

Kartu putih di tengah canvas, logo horizontal di atas, judul Archivo lebar, tombol "Masuk" kuning dengan teks hitam. Dibatasi ke `body[data-path="login"]` dan `update-password`, jadi website lain tidak tersentuh.

### 6.5 App HR / PWA (`inject.py` + `spa/hrms.css`)

- `brand.py`: `HR_NAME = "Inkasakti HR"`, `THEME_COLOR = "#16150F"` (bar status HP gelap, logo kuning menonjol).
- Ikon 192/512/apple-180/favicon dan 26 splash iOS dibuat dengan `scripts/make_icons.py` dari logo master. Splash berlatar night dengan mark kuning di tengah. Skrip ini bisa diulang kapan saja kalau logo berubah.
- Judul "Login to Frappe HR" diterjemahkan lewat `translations/id.csv` (bukan record Translation manual).

### 6.6 SPA (POS, CRM, Helpdesk)

`spa.css` mengimpor nilai token yang sama. App frappe-ui memakai variabel dan class sendiri, jadi peta khusus SPA tetap terbatas: warna primer, font, radius, latar. Masing-masing hanya aktif bila app terpasang.

## 7. Versi dan cache

- `V` di `hooks.py` diturunkan dari `inkasakti_theme.__version__`. Menaikkan versi (Semantic Versioning) otomatis memaksa browser mengambil CSS/JS baru, tanpa perlu mengedit `V` manual.
- Aset tetap disajikan sebagai file biasa di `public/` (tanpa `.bundle.*`/esbuild), seperti sekarang, jadi tidak ada ketergantungan pada pipeline build Frappe. `bench build --app inkasakti_theme` cukup untuk symlink aset.

## 8. Verifikasi

Lingkungan pengembangan (di repo, tanpa server):
1. `scripts/check_tokens.py`: gagal bila ada `#rgb/#rrggbb` atau `rgb()` mentah di luar `tokens.css` (pengecualian `inject.py` lewat `brand.py`).
2. `scripts/check_contrast.py`: semua pasangan teks/latar yang terdaftar memenuhi AA.
3. `python -m py_compile` untuk semua file Python, dan `node --check` untuk semua file JS.
4. `grep -ri fizmoh` hanya boleh menemukan `LICENSE`, `NOTICE.md`, dan dokumen.
5. `docs/preview.html`: halaman katalog statis (token, tombol, input, kartu, sidebar) untuk dicek visual tanpa ERPNext.

Di server (manual, oleh pemilik), setelah pasang:
- Desk: beranda, sidebar, list Sales Order, form Item, laporan Stock Balance, dialog.
- Login dan logout, ganti password.
- `/hrms` di HP: login, ikon dan nama saat "Add to Home Screen".
- Tab dan keyboard: fokus terlihat di sidebar, tombol, dan input.
- Dark mode (avatar → Toggle theme): harus kembali ke tampilan Frappe standar tanpa sisa kuning yang rusak.

## 9. Pemasangan dan update di server Proxmox

Pertama kali, dari folder bench (user `inkasakti`):
```bash
bench --site site1.local backup
# bila fizmoh_theme pernah dipasang:
bench --site site1.local uninstall-app fizmoh_theme && bench remove-app fizmoh_theme
bench get-app https://github.com/inkasakti/inkasakti-theme --branch main
bench --site site1.local install-app inkasakti_theme
bench build --app inkasakti_theme
bench --site site1.local clear-cache
bench restart
```
Catatan: `bench get-app` membaca nama paket dari repo, jadi foldernya menjadi `apps/inkasakti_theme`, walaupun nama repo GitHub `inkasakti-theme`.

Update theme setelah ada perubahan:
```bash
bench update --apps inkasakti_theme --no-backup   # atau: cd apps/inkasakti_theme && git pull
bench build --app inkasakti_theme && bench --site site1.local clear-cache && bench restart
```

Update ERPNext: `bench update` seperti biasa. Theme tidak terpengaruh karena tidak ada file inti yang diubah. Setelah update minor/mayor, jalankan daftar cek manual §8. Perbaikan apa pun dilakukan di repo theme.

## 10. Alur kerja Git

- Branch kerja: `inkasakti-design-system`. Setelah lolos verifikasi §8, merge ke `main`, lalu server menarik `main`.
- Commit kecil per tahap (token → peta Frappe → desk → beranda → login → HR → SPA → bersih-bersih). Setiap commit bisa ditarik dan dicoba sendiri.
- Tag rilis `v1.0.0` di akhir.

## 11. Keputusan builder (bisa dikoreksi)

- Font Archivo (§5.2), canvas `#F4F4F2`, night `#16150F`, dan warna status tanpa kuning.
- Prefix `--ik-` untuk token dan `ik-` untuk class.
- Penanda pilar sebagai satu-satunya elemen khas.
- Isi default beranda dan menu (§6.3).
- Bahasa sumber UI tetap Inggris lewat `__()` dengan terjemahan Indonesia (konsisten dengan cara ERPNext).
- Tidak memakai `@layer` (§3).

## 12. Risiko

| Risiko | Mitigasi |
|---|---|
| Frappe v16 minor update mengganti class atau markup desk | Andalkan variabel Frappe (lapisan 2). Selector komponen dibatasi dan dicatat. Daftar cek pasca-update. |
| Tombol primer kuning dengan teks putih (default Frappe) | Override teks tombol primer jadi hitam, diuji khusus. |
| Kuning terlalu dominan | Aturan pakai kuning (§5.1), ditinjau di preview dan di server. |
| SPA frappe-ui (HRMS/POS) berubah struktur saat update | Override SPA minimal, hanya variabel dan warna primer. |
| Lisensi | Kode MIT: hak cipta FizMoh tetap di `LICENSE`. Nama dan logo FizMoh dibuang sesuai `NOTICE.md`. |
