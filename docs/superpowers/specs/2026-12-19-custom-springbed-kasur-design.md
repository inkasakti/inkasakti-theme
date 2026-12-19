# Produk Custom: Springbed dan Kasur

Tanggal: 2026-12-19. Lanjutan dari `2026-12-17-produk-custom-design.md` (sofa dan dipan, sudah live di `/posapp/custom`).

## 1. Maksud

Kasir dan konsultan sudah bisa menghitung harga sofa dan dipan custom di POS. Springbed dan Kasur masih tampil sebagai "Segera". Fitur ini mengaktifkan keduanya memakai daftar harga 2026 (berlaku 24 Agustus 2026, foto dari pengguna), dengan alur keranjang, draft, Sales Order + DP, dan pembatalan yang sudah ada.

Sukses: kasir memilih springbed (ukuran, jenis kain, opsional dipan springbed + tambahan) atau kasur (kelas + ukuran), melihat harga yang dihitung server, lalu menyimpan draft, memasukkan ke keranjang, atau membuat Sales Order + DP, sama seperti sofa/dipan.

## 2. Tujuan, bukan tujuan, anti-tujuan

Tujuan
- Kategori Springbed dan Kasur aktif di halaman Custom.
- Harga hanya dari Item Price / Price List bawaan ERPNext, bisa diubah tanpa developer.
- Memakai ulang item JS (springbed) dan JD (kasur) yang sudah ada di ERP; tidak membuat item duplikat.

Bukan tujuan
- Harga kolom oranye (Januari, pelanggan lama) di daftar kasur. Hanya kolom biru (Update 2026).
- Kasur ukuran bebas. Kasur hanya dipesan dari daftar kode JD.
- Kasur kelas HQ: tidak ada harganya; tampil nonaktif "Segera" sampai Item Price diisi.
- Pilihan warna/motif kain springbed.
- Mengubah alur DP, Sales Order, draft, pembatalan.

Anti-tujuan
- Harga dihitung di frontend, atau angka harga ditulis di kode.
- Kombinasi tanpa harga (mis. Latex untuk lebar 90) diam-diam memakai harga ukuran lain.

## 3. Daftar harga (sumber)

Springbed (JS), harga total per jenis kain. Latex hanya ada untuk 120 ke atas.

| Kode | Ukuran | Motif | Knitting | Latex 1.5 | Latex 2.5 |
|---|---|---|---|---|---|
| JS 1 | 200×90 | 2.198.000 | 2.805.000 | - | - |
| JS 2 | 200×100 | 2.400.000 | 3.005.000 | - | - |
| JS 3 | 200×120 | 2.798.000 | 3.404.000 | 4.384.000 | 4.500.000 |
| JS 4 | 200×160 | 3.917.000 | 4.614.000 | 5.709.000 | 6.055.000 |
| JS 5 | 200×180 | 4.597.000 | 5.384.000 | 6.595.000 | 7.058.000 |
| JS 6 (Twin) | 200×90 | 5.184.000 | 6.393.000 | - | - |
| JS 7 (Twin) | 200×100 | 5.716.000 | 6.925.000 | - | - |
| JS 8 (Twin) | 200×120 | 6.876.000 | 8.030.000 | - | - |
| JS 9 | 200×200 | 5.155.000 | 6.057.000 | 7.268.000 | 7.905.000 |

Dipan springbed (dijual bersama springbed):

| Ukuran | Single Bed Motif | Dipan Confy | Dipan Standar | Standar tanpa sandaran |
|---|---|---|---|---|
| 90 | 2.639.000 | - | 2.146.000 | 1.698.000 |
| 100 | 2.960.000 | - | 2.345.000 | 1.894.000 |
| 120 | 3.600.000 | 5.264.000 | 2.714.000 | 2.266.000 |
| 160 | 4.719.000 | 6.977.000 | 3.548.000 | 3.100.000 |
| 180 | 5.356.000 | 7.812.000 | 4.119.000 | 3.671.000 |
| 200 | 5.838.000 | 8.683.000 | 4.655.000 | 4.207.000 |

Tambahan dipan springbed: sandaran kayu +636.000, kolam +636.000, laci +952.000 per laci, kancing +636.000, Single Bed Knitting +560.000.

Kasur (JD, "Daftar Harga Partai", kolom biru Update 2026). Kode per kelas; HQ tanpa harga. Kode ditulis seperti di foto; nama item di ERP bisa berbeda (lihat bagian 9).

| No | Biasa | Super | HQ | P×L×T | Biasa (Rp) | Super (Rp) |
|---|---|---|---|---|---|---|
| 1 | JD 00 | JD 40 | - | 180×75×5 | 140.000 | - |
| 2 | JD 01 | JD 41 | JD 71 | 190×90×5 | 165.000 | - |
| 3 | JD 02 | - | - | 190×90×7,5 | 230.000 | - |
| 4 | JD 03 | JD 43 | JD 73 | 190×90×10 | 306.000 | 347.000 |
| 5 | JD 04 | JD 44 | - | 190×90×15 | 436.000 | 494.000 |
| 6 | - | JD 45 | JD 75 | 200×90×15 | - | 530.000 |
| 7 | JD 06 | JD 46 | JD 76 | 190×150×10 | 506.000 | 577.000 |
| 8 | JD 07 | JD 47 | JD 77 | 190×150×15 | 706.000 | 812.000 |
| 10 | - | JD 49 | JD 79 | 200×160×15 | - | 930.000 |
| 11 | JD 1575 BS | - | - | 190×150×7,5 | 377.000 | - |
| 12 | JD 1175 BS | - | - | 190×120×7,5 | 294.000 | - |
| 13 | JD 1250 BS | JD 1250 SPR | JD 1250 HQ | 190×120×10 | 400.000 | 459.000 |
| 14 | JD 1255 BS | JD 1255 SPR | JD 1255 HQ | 190×120×15 | 565.000 | 683.000 |
| 15 | JD 1150 BS | - | - | 190×120×5 | 314.000 | - |
| 16 | - | JD 50 | JD 80 | 200×160×20 | - | 1.295.000 |
| 17 | - | JD 51 | JD 81 | 200×180×15 | - | 1.025.000 |
| 18 | - | JD 52 | JD 82 | 200×180×20 | - | 1.470.000 |
| 19 | - | JD 53 | - | 200×180×25 | - | 1.835.000 |
| 20 | - | JD 54 | - | 200×160×25 | - | 1.618.000 |
| 21 | - | JD 57 | - | 200×150×25 | - | 1.506.000 |
| 22 | - | JD 1000 SPR | JD 1000 HQ | 200×100×10 | - | 426.000 |
| 23 | - | JD 9020 SPR | JD 9020 HQ | 200×90×20 | - | 665.000 |
| 24 | - | JD 1005 SPR | JD 1005 HQ | 200×100×15 | - | 735.000 |

Bantal, guling, dan bantal kursi juga ada di daftar ini, tetapi tidak masuk Kasur custom (bagian 10).

## 4. Keputusan pengguna

- **[KEPUTUSAN]** Kolom Latex adalah harga total. Jenis kain springbed = Motif / Knitting / Latex 1.5 / Latex 2.5.
- **[KEPUTUSAN]** Dipan springbed adalah opsi di dalam kategori Springbed: pilih springbed, lalu opsional satu dari 4 jenis dipan + tambahan. Satu pesanan, baris harga terpisah.
- **[KEPUTUSAN]** Kasur custom = memesan kode JD dari daftar (kelas + ukuran) sebagai pesanan produksi dengan DP. Ukuran di luar daftar tidak bisa.
- **[KEPUTUSAN]** Harga kasur hanya kolom biru. HQ nonaktif "Segera" sampai harganya diisi.
- **[KEPUTUSAN]** Pendekatan A (lihat bagian 5).

## 5. Pendekatan

- **A. Perluas mesin custom yang ada (dipilih).** Springbed memakai `size_base` (bulatkan ke atas, prorata di atas ukuran terbesar). Jenis kain springbed = Price List, seperti tingkat bahan sofa. Item JS/JD dipakai ulang. Dipan springbed jadi item template baru dengan varian `Size`. Konsisten dengan sofa/dipan, lebar bebas jalan, harga diatur di ERPNext.
- B. Pilih barang JS/JD dari daftar dengan harga POS biasa, lalu Sales Order + DP. Kode paling sedikit, tetapi lebar bebas, jenis kain, dan paket dipan tidak bisa; tambahan dihitung manual. Ditolak.
- C. Seperti A dengan item Custom salinan JS/JD. Stok ready stock tidak tersentuh, tetapi data ganda dan harga di dua tempat; bertentangan dengan permintaan "tanpa duplikasi". Ditolak.

## 6. Desain

### 6.1 Data (ERPNext)

- Springbed: item JS 1–JS 9 yang ada (grup `RS | Springbed`) dipakai sebagai item baris Sales Order.
- Kasur: item JD yang ada (grup `RS | Kasur`) dipakai sebagai item baris.
- Price List jual baru (selling, IDR): `Custom Springbed | Motif`, `Custom Springbed | Knitting`, `Custom Springbed | Latex 1.5`, `Custom Springbed | Latex 2.5`, `Custom Dipan Springbed`, `Custom Kasur` (pola nama sama dengan `Custom Sofa | …`). Price List terpisah supaya tidak bentrok dengan harga ready stock di Standard Selling. Kombinasi "-" = tidak ada baris Item Price.
- Dipan springbed: 4 item template baru di grup baru `Custom | Dipan Springbed` (anak `Custom`), varian atribut `Size` 90/100/120/160/180/200 (Confy tanpa 90/100). Non-stock, seperti dipan custom.
- Item tambahan baru (non-stock, grup `Custom | Tambahan`): Sandaran Kayu, Kancing, Single Bed Knitting; harga di `price_list_tambahan` yang sudah ada. Kolam dan laci memakai item tambahan yang sudah ada (harga sama: 636.000, 952.000).
- `Inkasakti Custom Settings`, tambahan field:
  - Tabel `springbed_ukuran` (child baru): item (Link Item), lebar (Int), twin (Check).
  - Tabel `springbed_kain` (child baru): nama (Data, mis. "Latex 1.5"), price_list (Link Price List). Urutan tabel = urutan tab di POS.
  - `price_list_dipan_springbed` (Link Price List).
  - `item_sandaran_kayu`, `item_kancing`, `item_single_bed_knitting` (Link Item).
  - `model_single_bed` (Link Item): template dipan springbed yang boleh memakai Single Bed Knitting.
  - Tabel `kasur` (child baru): item (Link Item), kelas (Select Biasa/Super/HQ), ukuran (Data, "190×90×10"). Urutan tabel = urutan tampil.
  - `price_list_kasur` (Link Price List).
- CSV import baru di `docs/custom_order/import/`: lanjutan nomor (07 dst.) untuk price list, item dipan springbed + varian, item tambahan, Item Price springbed/dipan springbed/kasur/tambahan, dan isian settings (md). Hanya kode JD/JS yang ada di ERP yang diimpor; kode di foto yang tidak ada di ERP dicatat di md sebagai pertanyaan.

### 6.2 Aturan harga (server, `custom_order/`)

Springbed
- Input: lebar (angka bebas), twin (ya/tidak), jenis kain, qty.
- Ukuran baku = baris `springbed_ukuran` dengan nilai twin yang sama. Acuan = `size_base(lebar, ukuran baku)`.
- Harga = Item Price item acuan di Price List jenis kain × faktor (prorata di atas ukuran terbesar, sama dengan dipan).
- Jika item acuan tidak punya harga di jenis kain itu: tolak dengan pesan "{jenis kain} tidak tersedia untuk ukuran {acuan}". Tidak pernah memakai harga ukuran lain.
- **[CALL SAYA]** Twin: lebar di atas ukuran twin terbesar (120) ditolak ("Twin maksimal 120 cm"), tidak diprorata.

Dipan springbed (opsional, satu per springbed)
- Lebar dipan = lebar springbed (tidak diinput ulang). Tidak tersedia untuk twin (**[CALL SAYA]**).
- Harga = Item Price varian ukuran acuan di `price_list_dipan_springbed` × faktor yang sama. Ukuran tanpa harga (Confy 90/100) ditolak.
- Tambahan: sandaran kayu (ya/tidak), kolam (ya/tidak), laci (jumlah), kancing (ya/tidak), Single Bed Knitting (ya/tidak, hanya untuk `model_single_bed`). Masing-masing satu harga tetap dari `price_list_tambahan`, tidak diprorata. Harga kosong = tolak.
- **[CALL SAYA]** Semua tambahan boleh untuk semua jenis dipan springbed kecuali Single Bed Knitting; kasir yang menilai kecocokan.

Kasur
- Input: item JD (dari tabel `kasur`), qty.
- Harga = Item Price di `price_list_kasur`. Tanpa harga = nonaktif di katalog dan ditolak di server.

### 6.3 API

- `get_catalog("Springbed")`: daftar ukuran baku (non-twin dan twin), jenis kain dengan ukuran yang punya harga per jenis, model dipan springbed dengan ukuran berharga, dan tambahan yang tersedia (yang punya harga).
- `get_catalog("Kasur")`: baris tabel `kasur` dikelompokkan per kelas, masing-masing dengan item, ukuran, dan apakah berharga. Kelas tanpa satu pun harga = nonaktif.
- `compute`/`quote`: kategori baru `Springbed`, `Dipan Springbed`, `Kasur`. Satu spec = satu baris = satu item, sama dengan sekarang. Springbed + dipan = dua spec, dua baris keranjang; frontend mengirim keduanya.
- **[CALL SAYA]** Spec dipan springbed menyimpan lebar, twin=false, dan item springbed pasangannya di `spesifikasi` untuk produksi; server tidak memaksa dipan selalu berpasangan dengan springbed di keranjang.
- Modal (harga beli) tetap dari `price_list_modal` per item, hanya untuk peran tertentu.
- `KATEGORI_NONAKTIF` dihapus.

### 6.4 POS (`/posapp/custom`)

```
[Sofa | Dipan | Springbed | Kasur]

Springbed
 Lebar ___ cm  [ ] Twin
 Kain   : [Motif] [Knitting] [Latex 1.5] [Latex 2.5]   (nonaktif bila tak berharga untuk lebar ini)
 Dipan  : (o) Tanpa dipan ( ) Single Bed Motif ( ) Confy ( ) Standar ( ) Standar tanpa sandaran
 Tambahan dipan: [ ] Sandaran kayu [ ] Kolam  Laci [0] [ ] Kancing [ ] Single Bed Knitting
 Jumlah [1]                                      | Rincian: Springbed..., Dipan..., tambahan, Total

Kasur
 Kelas  : [Biasa] [Super] [HQ - Segera]
 Ukuran : kartu "190×90×10  JD 03  Rp306.000" ...
 Jumlah [1]
```

- Pola nonaktif sama dengan tab Kain/Kulit: tidak bisa di-hover atau diklik.
- Tombol Simpan draft / Masuk keranjang / Buat Sales Order + DP sama dengan sofa/dipan. Springbed + dipan masuk sebagai dua baris.
- Muat draft harus memulihkan form Springbed/Kasur dari `spesifikasi`.
- Teks baru masuk `main.pot` dan `id.po`.

## 7. Batasan

- Frappe 16 / ERPNext 16, app `inkasakti_theme`, posapp React di `terminal/posapp/src`.
- Pola kode sama dengan sofa/dipan: rumus murni di `rules.py`, akses data di `api.py`, settings via `settings.load()`.
- Semua tes lama tetap lulus (`python -m unittest discover -s tests`, `node --test tests/js/*.test.mjs`), lint posapp tidak menambah error.
- Item JS/JD adalah barang stok. Sales Order tidak menggerakkan stok; pengiriman nanti lewat alur ERPNext biasa.

## 8. Diserahkan ke pembangun

- Nama field dan child DocType persis, tata letak form settings.
- Struktur komponen React (form per kategori), selama pola picker dan nonaktif sama.
- Teks pesan error selain yang dikutip di atas.
- Nama item dipan springbed dan tambahan baru, selama mengikuti pola penamaan item custom yang ada.

## 9. Risiko dan hal terbuka

- Kode JD di foto mungkin tidak sama persis dengan nama item di ERP (mis. `JD 1175 BS` vs `JD 1175`, `JD 57`, `JD 1150 BS`). Ditangani di tahap import: dicocokkan, sisanya dicatat sebagai pertanyaan.
- Harga lama JS/JD di Standard Selling tidak diubah.

## 10. Hasil pemeriksaan pembangun (call saya)

- **[CALL SAYA]** Bantal, guling, bantal kursi tidak masuk Kasur custom: barang ready stock biasa, tanpa kelas/tebal.
- **[CALL SAYA]** Field baris untuk produksi (`custom_ik_*`): springbed → kain kosong (field Link ke Item), jenis kain di konfigurasi, ukuran = lebar asli (mis. "95 cm" / "100 cm Twin"; acuan tetap di baris harga); dipan springbed → ukuran = lebar, tambahan = daftar tambahan; kasur → ukuran = "190×90×10", konfigurasi = kelas. Warna kosong.
- **[CALL SAYA]** Dipan springbed menolak ukuran acuan tanpa harga (Confy 90/100). Daftar ukuran baku dipan springbed = semua varian `Size` template itu, bukan hanya yang berharga, supaya `size_base` tidak diam-diam naik ke 120. Kode tidak boleh memakai ulang `dipan_quote` apa adanya untuk perilaku ini.
- **[CALL SAYA]** Jumlah (qty) dipan = jumlah springbed; tambahan dihitung per unit. Satu input Jumlah di form.
- **[CALL SAYA]** Muat draft: tiap baris dipulihkan sendiri dari `spesifikasi`. Baris dipan springbed tanpa baris springbed tetap sah (lebarnya tersimpan di spesifikasi) dan dimuat sebagai baris tunggal.
- **[CALL SAYA]** Item JS/JD (barang stok) di Sales Order: `build_lines` sudah menulis `rate` dari server dan `ignore_pricing_rule=1`, jadi harga Standard Selling tidak terpakai. Submit Sales Order tidak memeriksa stok. Diverifikasi di uji penerimaan ERP (submit dan batal SO springbed + kasur sebagai kasir).
