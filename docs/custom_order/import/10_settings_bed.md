# Data awal springbed dan kasur: urutan impor dan isian settings

Lanjutan `06_settings.md`. Berkas ini untuk ditinjau pengguna. Jangan impor ke `erp.inkasakti.co.id` sebelum pengguna menyetujui.

Sumber: spec `docs/superpowers/specs/2026-12-19-custom-springbed-kasur-design.md` bagian 3 (foto daftar harga springbed JS, dipan springbed, dan "Daftar Harga Partai" kasur JD, kolom biru Update 2026). Nama item JS/JD dicek di ERP (hanya baca) pada 19 Desember 2026.

## Prasyarat

| Prasyarat | Tindakan |
| --- | --- |
| Berkas 01 sampai 06 sudah diimpor | Item Attribute `Size` sudah punya nilai 90, 100, 120, 160, 180, 200 (langkah 1 di `06_settings.md`); Price List `Harga Jual Standar` ada |
| Item Group `Custom \| Dipan Springbed` (anak `Custom`) | Dibuat `install.py` saat `bench migrate`. Item Group `Custom \| Tambahan` sudah ada |
| Item JS 1 sampai JS 9 dan item JD (grup `RS \| Springbed`, `RS \| Kasur`) | Sudah ada di ERP; dipakai ulang, tidak diimpor |
| UOM `Pcs` | Ada dan aktif |

## Urutan impor (Data Import)

Semua langkah "Insert New Records". Item dan Price List harus ada sebelum settings disimpan, karena Link di settings menolak nilai yang belum ada.

| No | Berkas | DocType | Isi |
| --- | --- | --- | --- |
| 1 | `07_price_list_bed.csv` | Price List | 6 Price List jual, IDR |
| 2 | `08_item_bed.csv` | Item | 4 template dipan springbed + 22 varian `Size`, 3 item tambahan (29 baris) |
| 3 | `09_item_price_bed.csv` | Item Price | 78 harga: springbed 26, dipan springbed 22, tambahan 3, kasur 27 |
| 4 | Isi manual | Inkasakti Custom Settings | Lihat di bawah |

Catatan:
1. Template ditulis sebelum variannya. Confy hanya punya varian 120/160/180/200 (tanpa 90 dan 100); tiga dipan lain punya 6 ukuran.
2. Kolom `catatan` di `09` kosong; ada hanya agar header sama dengan `05_item_price.csv`.
3. Kombinasi "-" di foto (mis. Latex untuk JS 1, 2, 6, 7, 8) tidak punya baris Item Price, sehingga ditolak oleh aplikasi.
4. Kode JS/JD di `09` memakai nama item ERP (lihat pemetaan di bawah).

## Isian Inkasakti Custom Settings

### Ukuran springbed (`springbed_ukuran`)

| Item | Lebar | Twin |
| --- | --- | --- |
| JS 1 | 90 | tidak |
| JS 2 | 100 | tidak |
| JS 3 | 120 | tidak |
| JS 4 | 160 | tidak |
| JS 5 | 180 | tidak |
| JS 9 | 200 | tidak |
| JS 6 | 90 | ya |
| JS 7 | 100 | ya |
| JS 8 | 120 | ya |

### Jenis kain springbed (`springbed_kain`)

Urutan tabel = urutan tab di POS.

| Nama | Price List |
| --- | --- |
| Motif | Custom Springbed \| Motif |
| Knitting | Custom Springbed \| Knitting |
| Latex 1.5 | Custom Springbed \| Latex 1.5 |
| Latex 2.5 | Custom Springbed \| Latex 2.5 |

### Field lain

| Field | Nilai |
| --- | --- |
| price_list_dipan_springbed | Custom Dipan Springbed |
| item_sandaran_kayu | CS-TAMBAH-SANDARAN-KAYU |
| item_kancing | CS-TAMBAH-KANCING |
| item_single_bed_knitting | CS-TAMBAH-SINGLE-BED-KNITTING |
| model_single_bed | CS-DIPAN-SB-SINGLE-BED-MOTIF |
| price_list_kasur | Custom Kasur |
| price_list_tambahan | Harga Jual Standar (sudah ada; harga sandaran kayu 636.000, kancing 636.000, Single Bed Knitting 560.000). Kolam dan laci memakai item tambahan dipan yang sudah ada |

### Kasur (`kasur`)

Urutan tabel = urutan tampil. Ukuran ditulis P×L×T dalam cm; tebal 7,5 cm ditulis "7,5". Kolom Kelas: Biasa, Super, HQ. Semua kode berikut dimasukkan; HQ (dan kode lain) tanpa harga di `09` tampil nonaktif ("Segera") sampai harganya diisi.

| Item (nama di ERP) | Kelas | Ukuran |
| --- | --- | --- |
| JD 00 | Biasa | 180×75×5 |
| JD 40 | Super | 180×75×5 |
| JD 01 | Biasa | 190×90×5 |
| JD 41 | Super | 190×90×5 |
| JD 71 HQ | HQ | 190×90×5 |
| JD 02 | Biasa | 190×90×7,5 |
| JD 03 | Biasa | 190×90×10 |
| JD 43 | Super | 190×90×10 |
| JD 73 HQ | HQ | 190×90×10 |
| JD 04 | Biasa | 190×90×15 |
| JD 44 | Super | 190×90×15 |
| JD 45 | Super | 200×90×15 |
| JD 75 HQ | HQ | 200×90×15 |
| JD 06 | Biasa | 190×150×10 |
| JD 46 | Super | 190×150×10 |
| JD 76 HQ | HQ | 190×150×10 |
| JD 07 | Biasa | 190×150×15 |
| JD 47 | Super | 190×150×15 |
| JD 77 HQ | HQ | 190×150×15 |
| JD 49 | Super | 200×160×15 |
| JD 79 HQ | HQ | 200×160×15 |
| JD 1575 BS | Biasa | 190×150×7,5 |
| JD 1175 | Biasa | 190×120×7,5 |
| JD 1250 | Biasa | 190×120×10 |
| JD 1250 SPR | Super | 190×120×10 |
| JD 1250 HQ | HQ | 190×120×10 |
| JD 1255 | Biasa | 190×120×15 |
| JD 1255 SPR | Super | 190×120×15 |
| JD 1255 HQ | HQ | 190×120×15 |
| JD 50 | Super | 200×160×20 |
| JD 80 HQ | HQ | 200×160×20 |
| JD 51 SPR | Super | 200×180×15 |
| JD 81 HQ | HQ | 200×180×15 |
| JD 52 SPR | Super | 200×180×20 |
| JD 82 HQ | HQ | 200×180×20 |
| JD 53 SPR | Super | 200×180×25 |
| JD 54 SPR | Super | 200×160×25 |
| JD 1000 SPR | Super | 200×100×10 |
| JD 1000 HQ | HQ | 200×100×10 |
| JD 9020 SPR | Super | 200×90×20 |
| JD 9020 HQ | HQ | 200×90×20 |
| JD 1005 SPR | Super | 200×100×15 |
| JD 1005 HQ | HQ | 200×100×15 |

### Pemetaan kode foto ke item ERP

- JD 1175 BS = JD 1175, JD 1250 BS = JD 1250, JD 1255 BS = JD 1255 (kelas Biasa).
- JD 51 = JD 51 SPR, JD 52 = JD 52 SPR, JD 53 = JD 53 SPR, JD 54 = JD 54 SPR (kelas Super).
- HQ di foto (JD 71, 73, 75, 76, 77, 79, 80, 81, 82) = "JD xx HQ". JD 1250/1255/1000/9020/1005 HQ sama persis.
- Kode lain sama persis dengan foto.

## Pertanyaan untuk pengguna

1. Dua kode kasur di foto tidak ada di ERP sehingga tidak diimpor: JD 1150 BS (Biasa 190x120x5, 314.000) dan JD 57 (Super 200x150x25, 1.506.000). Apakah item perlu dibuat di ERP, atau memang sudah tidak dijual?
2. Kasur HQ tidak punya harga di foto, jadi nonaktif. Kapan harga HQ tersedia?
3. ERP punya item springbed knitting terpisah (JS K 90, JS K 100, JS K 120, JS K160, JS K180, JS K 200, JS K 6, JS K 7, JS K 8). Impor ini menghargai Knitting pada JS 1 sampai 9 sesuai desain yang disetujui. Apakah pesanan Knitting sebaiknya memakai item JS K?
4. Nama item tambahan baru (`CS-TAMBAH-SANDARAN-KAYU`, `CS-TAMBAH-KANCING`, `CS-TAMBAH-SINGLE-BED-KNITTING`) dan dipan springbed (`CS-DIPAN-SB-...`) sudah sesuai?
5. Ketebalan 7,5 cm ditulis "7,5" di kolom ukuran kasur. Apakah cocok dengan penulisan di katalog?
