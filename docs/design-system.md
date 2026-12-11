# Inkasakti Design System

Sumber nilai: `inkasakti_theme/public/css/tokens.css`. Halaman ini menjelaskan cara memakainya. Kalau keduanya berbeda, `tokens.css` yang benar.

Contoh visual: buka `docs/preview.html` di browser.

## Karakter

Elegan, tenang, tegas. Dasar terang yang hangat, **kuning dipakai hemat sebagai sorotan**, dan hitam untuk penekanan. Satu-satunya elemen "berani" adalah **pilar**: batang kuning tipis dengan kepala bulat, diambil dari figur T di logo. Pilar menandai item yang sedang aktif.

## Warna

| Token | Nilai | Dipakai untuk |
|---|---|---|
| `--ik-yellow` | `#FFBA01` | Warna brand. Tombol utama, pilar, kartu sorotan |
| `--ik-yellow-strong` | kuning + 12% hitam | Hover dan tekan pada tombol kuning |
| `--ik-yellow-soft` | `#FFF3CC` | Baris terpilih, highlight, latar ikon modul |
| `--ik-yellow-ink` | `#8A6400` | Kuning untuk **teks/ikon** di latar terang |
| `--ik-black` | `#040001` | Hitam brand. Teks utama, teks di atas kuning |
| `--ik-night` | `#16150F` | Sidebar, kartu penekanan, latar app HR |
| `--ik-night-raised` | `#2A2920` | Item aktif di sidebar |
| `--ik-canvas` | `#F4F4F2` | Latar halaman |
| `--ik-surface` | `#FFFFFF` | Kartu, form, dialog |
| `--ik-text-muted` | `#5E5B55` | Label dan teks sekunder |
| `--ik-text-on-dark(-muted)` | `#FFFFFF` / `#A9A59C` | Teks di atas night |
| `--ik-line` | `#DEDCD6` | Garis pemisah |
| `--ik-field-line` | `#8C887F` | Tepi input dan checkbox |
| `--ik-success` / `--ik-danger` / `--ik-info` | `#1E6B3F` / `#B3261E` / `#2B5797` | Status. Tidak pernah kuning |

### Aturan kuning

1. Teks di atas kuning **selalu hitam** (kontras 12,2:1). Teks putih di atas kuning hanya 1,7:1, jadi **dilarang**; tes akan gagal.
2. Paling banyak **satu** elemen berlatar kuning luas per layar: kartu angka utama di beranda, atau tombol aksi utama.
3. Teks atau ikon kuning di atas putih memakai `--ik-yellow-ink`, bukan `--ik-yellow`.
4. Kuning tidak dipakai untuk peringatan atau status, supaya "kuning" selalu berarti Inkasakti.

Semua pasangan warna yang dipakai diperiksa terhadap WCAG AA oleh `tests/test_contrast.py`.

## Tipografi

- Satu keluarga: **Archivo** (variable, self-hosted, SIL OFL).
- Judul: `font-stretch: var(--ik-wide)` (112%), weight 700. Hurufnya melebar seperti teks "PT. INKASAKTI" di logo.
- Isi: lebar normal, weight 400/500/600.
- Angka di tabel dan kartu: `tabular-nums`.
- Skala: 12 / 13 / 14 / 16 / 20 / 24 / 32 px (`--ik-text-xs` … `--ik-text-3xl`).
- *Sentence case*. Tidak ada label ALL CAPS.

## Ruang, bentuk, kedalaman, gerak

- Jarak: kelipatan 4 px (`--ik-space-1` 4 … `--ik-space-8` 48).
- Radius sesuai hierarki: `sm` 8 px (input, tombol), `md` 14 px (kartu, dialog), `lg` 22 px (kartu beranda, header modul), `pill` (chip, shortcut).
- Bayangan: `--ik-shadow-1` untuk kartu (nyaris tak terlihat), `--ik-shadow-2` untuk menu dan dialog.
- Gerak hanya sebagai respons tindakan (hover, buka menu), 120–200 ms. Tidak ada efek "mengangkat" kartu. Semua gerak mati bila sistem meminta *reduced motion*.

## Fokus

Semua yang bisa dicapai keyboard menampilkan `--ik-focus`: cincin hitam dengan jarak putih. Terlihat di atas putih, canvas, maupun kuning.

## Komponen

| Komponen | Aturan |
|---|---|
| Tombol utama | Kuning, teks hitam. Hover: `--ik-yellow-strong` |
| Tombol biasa | Putih, tepi `--ik-field-line`, hover tepi hitam |
| Input | Putih, tepi `--ik-field-line`. Fokus: tepi hitam + cincin `--ik-yellow-soft` |
| Label field | 13 px, medium, `--ik-text-muted`, sentence case |
| Input nonaktif | `--ik-surface-sunk`, tepi `--ik-line`, teks muted. Nilai terkunci (mis. Territory) diberi ikon gembok |
| Pilihan ya/tidak | Segmented ala frappe-ui: lintasan `--ik-surface-sunk`, opsi aktif putih terangkat |
| Scrollbar (desktop) | Tipis 10 px, tanpa panah, jempol pill `--ik-text` 18%, 36% saat hover |
| Ikon | Sprite Lucide bawaan Frappe (`/assets/frappe/icons/lucide/icons.svg`), `stroke: currentColor` |
| Sidebar | Night. Item aktif: `--ik-night-raised` + pilar |
| Tab aktif | Teks hitam semibold, garis bawah hitam 2 px |
| Baris terpilih | `--ik-yellow-soft` |
| Kartu angka beranda | Kuning (utama), night (kedua, angka kuning), putih (sisanya) |
| Header modul | Putih, ikon kuning-tinta di lingkaran kuning-lembut. Aksi pertama kuning |

## Layar kamera swafoto

Latar `--ik-night`, bingkai wajah oval kuning (`--ik-yellow`), area di luar oval digelapkan. Tombol **Kirim** dan **Ambil foto**
kuning dengan teks hitam; **Ulangi** bergaris. Status di bawah kamera dalam kalimat pendek berbahasa Indonesia, dan pesan
kesalahan berwarna kuning di atas night. Notifikasi hasil berupa pil night di atas tab bawah.

## Logo

| File | Pakai di |
|---|---|
| `brand/logo-horizontal.png` | Kartu login, latar terang |
| `brand/logo-horizontal-on-dark.png` | Sidebar, latar night (teks putih) |
| `brand/mark.svg` | Ikon, favicon, panel login, app HR |
| `brand/logo.png` | Logo bertumpuk asli |

## Panduan frappe-ui

Desk, POS, HR app, CRM, dan Helpdesk mengikuti anatomi kontrol frappe-ui (tinggi 28/32/36 px, radius 8 px, label di atas field, dialog tanpa garis header/footer) dengan warna dan font Inkasakti. Varian `subtle` frappe-ui (isi abu-abu tanpa tepi) diganti ke field putih bertepi agar sama di semua aplikasi. Aturan ada di `css/desk/controls.css`, `css/spa/spa.css`, `css/hr/app.css`, dan `terminal/posapp/src/theme/frappe-ui.css`.

## Menambah komponen baru

1. Pakai token yang ada. Kalau butuh nilai baru, tambahkan token di `tokens.css` lengkap dengan komentar perannya, dan tambahkan pasangan kontrasnya di `tests/test_contrast.py`.
2. Override desk ditulis di dalam `html:not([data-theme="dark"]) { … }`.
3. `!important` hanya untuk melawan `!important` milik Frappe, dan diberi komentar alasan di baris yang sama.
4. Jalankan tes (lihat README).
