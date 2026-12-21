# Data awal produk custom: urutan impor dan isian settings

Berkas di folder ini adalah data awal untuk ditinjau pengguna. Jangan impor ke `erp.inkasakti.co.id` sebelum pengguna menyetujui.

Sumber:
- Foto "Daftar Harga Sofa Update 2026" (41 baris, 7 kolom bahan).
- Foto daftar dipan (berlaku 24 Agustus 2026). Foto jelas diterima 17 Desember 2026; semua harga dipan dan bongkar pasang sudah dicocokkan dengannya.
- Whimsical "Sitemap Inkasa", mindmap "Kain Pilihan Inkasa" (475 baris).
- Spec `docs/superpowers/specs/2026-12-17-produk-custom-design.md`.

## Prasyarat

Periksa hal berikut sebelum impor. Pembacaan ERP (hanya baca) dilakukan 17 Desember 2026.

| Prasyarat | Status 17 Des 2026 | Tindakan |
| --- | --- | --- |
| Item Group `Kain & Kulit` di bawah `Raw Material` | Ada (19 Des 2026) | Semua item bahan masuk grup ini. Kain atau kulit ditentukan dari kode (`KAIN-`/`KULIT-`), bukan dari grup |
| Item Group `Custom` dan anaknya (`Custom \| Sofa`, `Custom \| Sofa Aksesori`, `Custom \| Dipan`, `Custom \| Springbed`, `Custom \| Kasur`, `Custom \| Tambahan`) | Belum ada | Dibuat `install.py` saat `bench migrate` |
| UOM `Meter` dan `Pcs` | Ada dan aktif | Tidak ada. `Nos` tidak aktif di ERP, jadi item model dan tambahan memakai `Pcs`, sama dengan item lain |
| Item Attribute `Colour` dan `Size` | Ada, masing-masing 5 nilai (Colour: Red, Green, Blue, Black, White; Size: Extra Small sampai Extra Large). Belum ada nilai 90 sampai 200 | Lihat langkah 1 |
| Stock Settings `item_naming_by` | Belum dicek | Harus `Item Code`, agar kode item dan kode varian di berkas dipakai apa adanya |
| Price List `Harga Jual Standar` | Ada | Dipakai untuk item tambahan |

## Urutan impor (Data Import)

Berkas 02 sampai 05 memakai nama field sebagai judul kolom (`fieldname`, dan `tabel.field` untuk tabel anak). Data Import Frappe mengenali bentuk ini. Berkas 01 adalah daftar nilai baru (`attribute`, `attribute_value`, `abbr`), bukan berkas Data Import.

| No | Berkas | DocType | Jenis impor | Isi |
| --- | --- | --- | --- | --- |
| 1 | `01_colour.csv` | Item Attribute | Tambah baris lewat form atau skrip (bukan Data Import) | Hanya nilai baru: `Colour` 197 warna bahan, `Size` 90/100/120/160/180/200 |
| 2 | `02_item_bahan.csv` | Item | Insert New Records | 11 template bahan + 197 varian warna |
| 3 | `03_item_model.csv` | Item | Insert New Records | 41 model/aksesori sofa, 9 template dipan + 54 varian `Size`, 8 item tambahan |
| 4 | `04_price_list.csv` | Price List | Insert New Records | 9 Price List jual, IDR |
| 5 | `05_item_price.csv` | Item Price | Insert New Records | 288 harga |
| 6 | Isi manual | Inkasakti Custom Settings | Form | Lihat bagian settings di bawah |

Catatan per langkah:
1. **Langkah 1 hanya menambah.** Tepat sebelum impor, baca ulang Item Attribute `Colour` dan `Size` di ERP. Tambahkan hanya baris `01_colour.csv` yang nilainya belum ada (dibandingkan per nilai, tanpa membedakan huruf besar dan kecil). Tambahkan lewat form Item Attribute atau skrip yang menambah baris (`doc.append` lalu `doc.save`). Jangan pernah memakai Data Import "Update Existing Records" untuk Item Attribute: impor itu mengganti seluruh tabel nilai dan diam-diam menghapus nilai yang tidak ada di berkas. Bila singkatan berkas bentrok dengan nilai baru di ERP, ganti singkatannya dulu.
2. Nilai warna diberi awalan nama bahan (mis. `Hummer Black`), karena ERPNext menolak nilai atau singkatan ganda dalam satu atribut, tanpa membedakan huruf besar dan kecil. Singkatan memakai awalan bahan (mis. `HUM-01`, `RIV-301`).
3. Template ditulis sebelum variannya di berkas yang sama. Data Import memproses baris berurutan, jadi template selalu lebih dulu tersimpan.
4. Kode varian warna: `<template>-<kode>`. Kode diambil dari kode di Whimsical bila ada (Austin `AP-01` menjadi `01`, Rivoli `301`, Brentwood `237`, Hylos `080`). Bahan tanpa kode diberi nomor urut sesuai urutan Whimsical.
5. Kolom `catatan` di `05_item_price.csv` tidak punya field tujuan. Data Import melewatinya; kolom ini hanya untuk peninjauan.
6. `is_stock_item`: bahan = 1 (bahan baku, satuan `Meter`; PRD menyebut kain dihargai per meter), model dan tambahan = 0.
7. Kimmy dan Legacy dibuat sebagai template tanpa varian (Whimsical tidak punya daftar warnanya). Template tidak bisa dipakai di transaksi stok sampai variannya ada.

## Isian Inkasakti Custom Settings

Buka **Inkasakti Theme** (`/desk/inkasakti-theme`) dan pilih **Produk Custom Setting**.

### Tingkat bahan (`tingkat_bahan`)

Gunakan template bahan **stok real** ERP (grup `Kain & Kulit`, atribut varian `Varian Kain`, satuan `Meter`). Kolom `Grup` (`Kain` / `Kulit`) menentukan tab di halaman Custom POS; jika kosong, sistem memakai fallback prefiks `KULIT-`.

| Bahan | Grup | Price List sofa | Price List dipan |
| --- | --- | --- | --- |
| Kimmy | Kain | Custom Sofa \| Kimmy-Clio | Custom Dipan \| Kimmy |
| Clio | Kulit | Custom Sofa \| Kimmy-Clio | Custom Dipan \| Kimmy |
| Hummer | Kulit | Custom Sofa \| Hummer-Brentwood-Hylos | Custom Dipan \| Upgrade |
| Brentwood | Kain | Custom Sofa \| Hummer-Brentwood-Hylos | Custom Dipan \| Upgrade |
| Hylos | Kain | Custom Sofa \| Hummer-Brentwood-Hylos | Custom Dipan \| Upgrade |
| Legacy | Kain | Custom Sofa \| Legacy | Custom Dipan \| Upgrade |
| Rivoli | Kain | Custom Sofa \| Rivoli | Custom Dipan \| Upgrade |
| Austin | Kulit | Custom Sofa \| Austin | Custom Dipan \| Upgrade |
| Navaro | Kulit | Custom Sofa \| Navaro-Retro | Custom Dipan \| Upgrade |
| Retro | Kulit | Custom Sofa \| Navaro-Retro | Custom Dipan \| Upgrade |
| Capella | Kulit | Custom Sofa \| Capella | Custom Dipan \| Upgrade |

Pengaturan stok real bahan:

| Field | Nilai | Keterangan |
| --- | --- | --- |
| `gudang_bahan` | `Gudang Bahan Baku - IKS` | Gudang pembacaan `Bin.actual_qty`. Kosongkan untuk menjumlahkan semua gudang |
| `cek_stok_bahan` | `1` (aktif) | Nonaktifkan warna/bahan dengan stok <= stok minimal di POS dan tolak saat simpan/buat pesanan |
| `stok_minimal_bahan` | `0` | Warna dianggap tersedia jika stok real lebih besar dari angka ini |

Saat pesanan dibuat dari halaman Custom, `custom_ik_kain` pada `Quotation Item` / `Sales Order Item` menautkan langsung ke SKU varian stok real (mis. `KM-13`, `AS-2`). `custom_ik_spesifikasi` tetap menyimpan `bahan` (template), `warna`, dan `warna_item_code`.

### Item tambahan

Masukkan satu kode template Item per baris pada kedua kolom teks berikut. Migrasi hanya mengisi kolom yang belum pernah disimpan.

| Field | Nilai awal | Jika dikosongkan |
| --- | --- | --- |
| `sofa_tanpa_dudukan_tunggal` | `CS-SOFA-KERANG` dan `CS-SOFA-PRINCESS` tidak bisa memakai dudukan tunggal | Semua model sofa dengan dudukan boleh memakai dudukan tunggal |
| `bahan_laci_kulit` | Hanya `Austin` dan `Hummer` (atau kode lama `KULIT-AUSTIN` dan `KULIT-HUMMER` sebelum migrasi data) yang boleh memakai laci | Semua dipan berbahan kulit tidak bisa memakai laci. Bahan kain tetap boleh |

Isi tabel `produk_tambahan` sesuai urutan tampilan. Pilih `item` dan `kelompok` (Bantal, Meja, atau Lainnya). Katalog **Tambahan** hanya menampilkan item aktif yang punya harga di setidaknya satu Price List sofa pada tabel tingkat bahan. Produk ini juga bisa dipilih sebagai tambahan sofa dan tidak muncul di daftar model sofa.

Jika tabel kosong, katalog memakai item aktif di grup `Custom | Sofa Aksesori` dengan awalan `CS-AKS-BANTAL-` dan `CS-AKS-MEJA-`. Migrasi mengisi tabel kosong dari daftar yang sama jika item sudah tersedia. Stool tetap masuk daftar model sofa.

### Bongkar pasang (`bongkar_pasang`)

| Ukuran | Item |
| --- | --- |
| 90 | CS-BONGKAR-PASANG-90 |
| 120 | CS-BONGKAR-PASANG-120 |
| 160 | CS-BONGKAR-PASANG-160 |
| 180 | CS-BONGKAR-PASANG-180 |
| 200 | CS-BONGKAR-PASANG-200 |

Foto tidak memuat bongkar pasang ukuran 100. Dengan tabel ini, lebar 91–120 memakai harga ukuran 120.

### Field lain

| Field | Nilai |
| --- | --- |
| item_dudukan_tunggal | CS-TAMBAH-DUDUKAN-TUNGGAL |
| item_laci | CS-TAMBAH-LACI |
| item_kolam | CS-TAMBAH-KOLAM |
| dipan_tanpa_kolam | CS-DIPAN-MOLISS |
| price_list_tambahan | Harga Jual Standar |
| price_list_modal | Harga Beli Standar |
| peran_lihat_modal | Peran Manajer, Administrator, dan admin stok (nama role dicek di ERP) |
| peran_dp_kurang | Peran Manajer (nama role dicek di ERP) |
| dp_persen | 50 |
| refund_pelanggan_persen | 80 |
| refund_perusahaan_persen | 100 |
| batas_perjanjian | 5000000 |
| masa_berlaku_draft_hari | 30 |
| estimasi_selesai_hari | 14 |
| akun_dp | 2121.002 - Uang Muka Pelanggan - IKS |
| akun_cancellation_fee | 4480.000 - Pendapatan Lain lain - IKS |

## Jumlah warna dari Whimsical

| Bahan | Jumlah | Perkiraan di spec |
| --- | --- | --- |
| Hummer | 42 | 42 |
| Austin | 30 | 30 |
| Clio | 31 | ±27 |
| Brentwood | 25 | ±24 |
| Rivoli | 22 | 22 |
| Hylos | 20 | ±20 |
| Retro | 10 | 11 |
| Navaro | 9 | 9 |
| Capella | 8 | 8 |
| Kimmy, Legacy | 0 | 0 |

## Perlu verifikasi

Semua harga sofa, dipan, dan bongkar pasang sudah dicocokkan dengan foto jelas (17 Desember 2026). Hasilnya:
- Dipan Throne Kimmy 200 diubah dari 8.972.000 (PRD) menjadi 8.932.000 (foto).
- Dipan Throne Upgrade 120 tertulis jelas 6.410.000 di foto. Angka ini jauh di atas pola (Kimmy 120 = 5.130.000), tetapi tidak diubah.
- Bongkar pasang 160 tertulis jelas 636.000 di foto; PRD dan spec menulis 634.000. Berkas memakai 636.000.
- Bongkar pasang 120 tertulis jelas 510.000.
- Angka lain sama dengan foto.

Yang masih perlu dicek:
1. Bongkar pasang ukuran 100 tidak ada di foto.
2. Kolam untuk Dipan Flat: keterangan Flat di foto tidak menyebut kolam ("Dipan datar"). Keterangan Moliss menulis "Dipan kolam" tanpa harga tambahan, jadi Moliss sudah berkolam dan tambahan kolamnya ditolak. Bila Flat juga tanpa kolam, tambahkan `CS-DIPAN-FLAT` ke `dipan_tanpa_kolam`.
3. Catatan foto dipan "Dipan laci kulit hanya bisa Austin/Hammer" diterapkan melalui `bahan_laci_kulit`. Nama bahan di ERP adalah Hummer.
4. Catatan kanan foto sofa terpotong. Yang terbaca: kaki kayu 24.000/bh, kaki retro besi 42.000/bh, sofa promo (kain Mulan, Milena, Hope) 4.500.000, dan sofa promo pakai kaki stainless. Item kaki dan promo belum ada di berkas. Harga dudukan tunggal 112.000 sudah dikonfirmasi pengguna (19 Desember 2026) dan dihitung oleh rule `sofa_quote`.
5. Sofa Tangan Bantal, kolom Hummer/Brentwood/Hylos: terbaca jelas 1.759.000. Polanya janggal (model sejenis 1.721.000), tetapi angka tidak diubah.
6. Nama baris 23 di foto tertulis "sofa Reclining Lama & Baru" (huruf kecil). Di berkas ditulis "Sofa Reclining Lama & Baru".
7. Ejaan warna dari Whimsical dipakai apa adanya, termasuk kemungkinan salah ketik: Marron, Dep Purple, Cappucino, Megic Purple, Mind, Gianoly, Flaminggo, Coffe, Inova, Pistacchio, Strom.
8. Retro hanya punya 10 warna di Whimsical, bukan 11.
9. Daftar warna Kimmy dan Legacy belum ada.
10. Daftar harga springbed (JS 1 sampai JS 9), dipan standar/confy/single bed, dan kasur partai (JD) kini ada di foto. Spec masih menandai springbed dan kasur sebagai placeholder nonaktif, jadi harganya belum masuk berkas.

## Pertanyaan untuk pengguna

1. Bongkar pasang tidak punya ukuran 100. Lebar 91–120 memakai harga ukuran 120. Apakah benar?
2. Item model dan tambahan memakai satuan `Pcs`, karena `Nos` tidak aktif di ERP. Apakah setuju?
3. Apa nama role yang tepat untuk `peran_lihat_modal` (Manajer, Administrator, admin stok) dan `peran_dp_kurang` (Manajer)?
4. `price_list_modal` (`Harga Beli Standar`) belum diberi harga di berkas ini. Harga modal tetap tersembunyi sampai Item Price modal diisi. Siapa yang mengisinya?
5. Apakah Stock Settings `item_naming_by` sudah `Item Code`? Periksa sebelum impor; bila memakai Naming Series, kode item di berkas tidak dipakai.
