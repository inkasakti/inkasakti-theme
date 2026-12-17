# Rancangan: Tab "Custom" di POS Inkasakti (produk custom)

Tanggal: 17 Desember 2026. Status: disetujui pengguna 17 Desember 2026 (jawaban putaran 3 sudah dimasukkan). Sumber: PRD ERP Inkasakti v0.12, lampiran konteks, dua foto daftar harga (sofa dan dipan 2026), pembacaan ERP lewat MCP (hanya baca), repo `inkasakti/inkasakti-theme`, Whimsical "Sitemap Inkasa".

Tanda **[KEPUTUSAN]** = diputuskan pengguna. **[CALL SAYA]** = usulan saya, belum dikonfirmasi; mohon diperiksa.

## 1. Maksud dan alasan

Kasir dan konsultan produk perlu menghitung harga produk custom (sofa, dipan, springbed, kasur) dari daftar harga 2026 tanpa hitung manual. Harga harus konsisten, spesifikasi harus sampai ke produksi, dan uang muka tidak boleh tercatat sebagai omset.

Hasil akhir: ikon "Custom" di sidebar `/posapp` membuka halaman penghitung. Hasilnya bisa disimpan sebagai draft, dimasukkan ke keranjang, atau menjadi Sales Order.

## 2. Tujuan, bukan-tujuan, anti-tujuan

Tujuan
- Harga otomatis benar untuk sofa dan dipan sesuai daftar harga 2026 beserta aturan tambahan.
- Harga bisa diedit pengguna tanpa developer, dan terhubung ke item di modul Stock.
- Draft bisa dibuka lagi lalu dijadikan Sales Order atau diisi ke keranjang.
- Spesifikasi (model, kain, warna, ukuran, tambahan) tersimpan di dokumen untuk produksi.
- Springbed dan kasur: alur disiapkan sebagai placeholder, tidak aktif.

Bukan-tujuan (versi ini)
- Daftar harga springbed dan kasur (belum ada) serta menjalankan alurnya.
- Rencana produksi, BOM, Work Order otomatis dari pesanan custom, upah tukang.
- Pengeditan foto dan posting Instagram, pengiriman, retur setelah barang diterima.
- Pengecekan stok kain/warna.

Anti-tujuan (dianggap gagal walau jalan)
- Daftar harga dobel: satu di ERP, satu lagi di kode.
- DP tercatat sebagai pendapatan.
- Harga modal terlihat oleh peran yang tidak berwenang.
- Kombinasi model-kain yang tidak tersedia ("-") bisa dipilih.

## 3. Batasan yang ditemukan

- `/posapp` adalah aplikasi React (`terminal/posapp/src`, rute di `routes.jsx`, halaman di `pages/`). Backend di `terminal/easy_pos`; kustomisasi ERP di `inkasakti_theme`. Pola aplikasi terpisah dipertahankan, inti Frappe/ERPNext tidak diubah.
- Modul Desk "Inkasakti Theme" sudah ada (halaman `/desk/inkasakti-theme`) berisi DocType seperti `Inkasakti POS Settings`, `Inkasakti HR Settings` (Single), dan tabel anak. DocType baru mengikuti pola itu.
- Invoice POS memakai `update_stock=1` dan stok negatif dilarang. Barang custom tidak boleh lewat invoice POS.
- Price List yang ada hanya `Harga Jual Standar` dan `Harga Beli Standar`. Item bukan template varian (`has_variants=0`); grup "RS | Sofa" kosong. Item Attribute `Size` dan `Colour` sudah ada.
- Akun ada: `2121.001 Dp Penjualan - IKS` (kewajiban, tetapi jenis akun "Bank") dan `4480.000 Pendapatan Lain lain - IKS`. Pengaturan "advance received account" ERPNext mungkin menolak jenis "Bank"; perlu dicek saat implementasi.
- Profil POS melarang ubah harga lewat opsi profil; diskon memakai aturan diskon/kupon yang sudah ada di POS.
- Data harga dari foto ada yang kurang terbaca; angka harus diverifikasi sebelum diimpor (PRD B7).

## 4. Pendekatan

A. **ERPNext bawaan untuk harga (dipilih).** Model = item; harga = Item Price di Price List per tingkat harga; draft = Quotation; pesanan = Sales Order. Aturan tambahan disimpan di satu DocType Single baru. Alasan: tidak ada duplikasi harga, bisa diedit di layar Item Price yang sudah ada, terhubung ke Stock.

B. DocType khusus untuk matriks harga. Ditolak: menduplikasi Item Price dan tidak terhubung ke item Stock.

C. Aturan harga di kode. Ditolak: tidak bisa diedit tanpa developer.

**[KEPUTUSAN]** Pengguna memilih A, dan menambah DocType khusus di modul Inkasakti Theme hanya bila ada kebutuhan yang tidak tertutup bawaan ERPNext.

## 5. Rancangan

### 5.1 Halaman

Ikon "Custom" di sidebar (posisi mengikuti panah merah: di bawah ikon kasir). Rute `/posapp/custom`.

```
[Kategori: Sofa | Dipan | Springbed(nonaktif) | Kasur(nonaktif)]
Model        : [kartu model ...]                 | Rincian harga
Bahan        : [Kain] [Kulit]  -> warna/varian    |  Model x jumlah   Rp ...
Konfigurasi  : set [2,2,1] [2,1,1] + tunggal [2] |  Dudukan tunggal  Rp ...
             / lebar dipan ___ cm                 |
Tambahan     : laci, kolam, bongkar pasang        |  Tambahan         Rp ...
Jumlah       : [ 1 ]                              |  Diskon / kupon   Rp ...
                                                  |  Total   Rp ...   (Modal: peran tertentu)
[Simpan draft] [Muat draft] [Masuk keranjang] [Buat Sales Order + DP]
```

- **[KEPUTUSAN]** Pemilihan bahan memakai tab Kain/Kulit. Tab yang kosong (tidak ada bahan tersedia untuk model terpilih) dibuat nonaktif: tidak bisa di-hover atau diklik, sebagai tanda kosong. Bahan yang tidak tersedia untuk model tersebut (harga "-") juga nonaktif.
- **[CALL SAYA]** "Tersedia" berarti ada baris harga untuk model di tingkat harga bahan itu. Stok kain/warna belum dicek.

### 5.2 Data (ERPNext)

- Item Group baru: `Kulit` (di bawah Raw Material; `Kain` sudah ada), serta `Custom | Sofa`, `Custom | Dipan`, `Custom | Springbed`, `Custom | Kasur`, `Custom | Tambahan`.
- **[KEPUTUSAN]** Bahan (kain dan kulit) dibuat sebagai item template dengan varian warna (atribut `Colour`), warna diambil dari Whimsical "Sitemap Inkasa", mindmap "Kain Pilihan Inkasa" (475 baris, dibaca seluruhnya). Kain (grup `Kain`): Kimmy, Brentwood, Hylos, Legacy, Rivoli. Kulit (grup `Kulit`): Clio, Hummer, Austin, Navaro, Retro, Capella. Clio dan Hummer adalah kulit (ralat pengguna).
- Jumlah warna di Whimsical: Hummer 42, Austin 30 (AP-01…AP-30), Clio ±27, Brentwood ±24, Rivoli 22 (301…322), Hylos ±20 (kode angka), Retro 11, Navaro 9, Capella 8. **Kimmy dan Legacy tidak punya daftar warna di Whimsical**: template dibuat tanpa varian sampai pengguna memberi daftar warna.
- Item model: satu item per model sofa (41 baris daftar harga, termasuk stool, meja, bantal). Dipan: satu item template per jenis (9 jenis) dengan varian `Size` 90/100/120/160/180/200.
- **[CALL SAYA]** Item model adalah non-stock di versi ini, supaya tidak berbenturan dengan aturan stok negatif. Pelacakan stok barang jadi custom ditunda (lihat bagian 8).
- Price List jual baru (selling): sofa 7 (Kimmy/Clio; Hummer/Brentwood/Hylos; Legacy; Rivoli; Austin; Navaro/Retro; Capella) dan dipan 2 (Kimmy; Upgrade). Kombinasi "-" = tidak ada baris Item Price.
- **[KEPUTUSAN]** Kaki (kayu Rp24.000, retro besi Rp42.000) ditunda ke tahap berikutnya; jumlah kaki per dudukan didiskusikan dulu dengan tukang.
- Item tambahan dengan harga sendiri: laci Rp952.000, kolam Rp636.000, bongkar pasang per ukuran (385.000; 510.000; 634.000 untuk 160 (PRD: 636.000 di foto, perlu verifikasi); 765.000; 890.000), dan tambahan dudukan tunggal Rp112.000.
- DocType Single baru `Inkasakti Custom Settings` (modul Inkasakti Theme) menyimpan: pemetaan bahan ke tingkat harga sofa dan dipan, item tambahan di atas, daftar ukuran baku per kategori, persen DP (50), refund pelanggan/perusahaan (80/100), batas perjanjian tertulis (Rp5.000.000), akun DP dan akun cancellation fee.
- Custom Field pada Quotation Item dan Sales Order Item: jenis, kain, warna, ukuran, konfigurasi dudukan, tambahan, catatan produksi. Pada Quotation dan Sales Order: `Perjanjian tertulis dibuat` dan `Jenis pesanan`.
- Harga modal: dibaca dari `Harga Beli Standar` untuk item terkait; ditampilkan hanya ke peran Manajer, Administrator, dan admin stok (**[CALL SAYA]**). Diedit lewat layar harga yang ada.

### 5.3 Aturan harga (server)

Sofa
- Harga dasar = harga per dudukan di tingkat bahan × total dudukan.
- **[KEPUTUSAN]** Pesanan sofa terdiri atas satu atau beberapa **set** (mis. `2,2,1` dan `2,1,1`) ditambah **dudukan tunggal tambahan** di luar set. Angka 1 di dalam set tidak dikenai biaya ekstra; setiap dudukan tunggal tambahan dikenai Rp112.000. Contoh pengguna: `22111` = set `2,2,1` + 2 dudukan tunggal di belakang → ekstra 2 × 112.000. Pesanan besar dipisah menjadi beberapa set, mis. set `2,2,1` + set `2,1,1` + tunggal tambahan.
- Kasir memasukkan set dan jumlah tunggal tambahan secara eksplisit; sistem tidak menebak pemecahan set.
- Stool, meja, bantal: harga × jumlah, tanpa aturan dudukan tunggal.
- Paket promo (221, sudut) dicatat terpisah dari harga custom.

Dipan
- **[KEPUTUSAN]** Kolom "Kimmy" berlaku untuk Kimmy dan Clio (setara di tabel sofa); kolom "Upgrade" untuk bahan lain. Tingkat harga sofa mengikuti kolom tabel daftar harga, terlepas dari grup Kain/Kulit.
- **[KEPUTUSAN]** Input lebar berupa angka bebas. Harga mengambil ukuran baku terdekat di atasnya (195 → harga 200); di atas ukuran baku terbesar (200) dihitung prorata dari barang acuan.
- **[CALL SAYA]** Rumus prorata = harga ukuran terbesar × (lebar / ukuran terbesar). Hanya lebar yang memengaruhi harga; panjang dan tinggi dicatat sebagai spesifikasi.
- **[KEPUTUSAN]** Laci dihitung per jumlah laci. Laci kulit hanya untuk Austin atau Hummer (catatan foto). Kolam +Rp636.000 (tidak tersedia untuk Moliss). Bongkar pasang menurut ukuran.

Springbed dan kasur
- **[KEPUTUSAN]** Alur disiapkan (kategori tampil, input ukuran, mesin harga ukuran yang sama dengan dipan), tetapi tombol dan penyimpanan dinonaktifkan sampai daftar harga ada.

### 5.4 Keranjang, DP, dan pesanan

- **[KEPUTUSAN]** Pesanan custom menjadi Sales Order. Keranjang yang sama dipakai, tetapi perilakunya berbeda untuk custom dan ready stock.
- **[CALL SAYA]** Keranjang campuran dipecah saat bayar: baris ready stock menjadi invoice POS seperti sekarang; baris custom menjadi Sales Order dengan DP.
- **[KEPUTUSAN]** DP tidak dihitung sebagai omset di laba-rugi: DP dicatat sebagai Payment Entry atas Sales Order ke akun `2121.001 Dp Penjualan` (kewajiban). Pendapatan baru muncul saat Sales Invoice diterbitkan.
- **[CALL SAYA]** DP default 50% dan boleh lebih tinggi; kurang dari 50% hanya oleh Manajer. Total di atas Rp5.000.000: kotak `Perjanjian tertulis dibuat` wajib dicentang sebelum Sales Order disubmit.
- **[KEPUTUSAN]** Draft: dapat dibuka lagi dan diteruskan ke Sales Order atau keranjang. **[CALL SAYA]** Draft = Quotation draft (konversi ke Sales Order memakai fitur bawaan).
- **Pembatalan** (maksud pengguna dibaca sebagai fitur pembatalan dengan cancellation fee 20%): tombol batalkan di Sales Order custom meminta penyebab (pelanggan / perusahaan). Pelanggan: kembalikan 80% DP, 20% dipindah dari akun DP ke `4480.000 Pendapatan Lain lain`. Perusahaan: kembalikan 100%.
- **[KEPUTUSAN]** Konsultan boleh memberi diskon memakai aturan diskon dan kupon yang sudah ada di POS (bukan ubah harga bebas).

### 5.5 Kode

- Frontend: `terminal/posapp/src/pages/CustomOrderPage.jsx`, rute `/posapp/custom` di `routes.jsx`, ikon di sidebar `AppLayout`.
- Backend: modul baru `inkasakti_theme/custom_order/` (pola sama dengan `pos_payment/` dan `kasbon/`) berisi DocType settings, API katalog dan hitung harga, serta pembuatan draft/Sales Order/pembatalan. Perhitungan harga hanya di server; frontend menampilkan hasilnya.
- Data awal (item, varian warna, Price List, Item Price) diimpor dengan Data Import yang bisa ditinjau, bukan skrip diam-diam.

## 6. Pengujian penerimaan (contoh angka dari foto)

- Sofa Premium, kain Kimmy (1.357.000/dudukan), set `2,2,1` + 2 tunggal tambahan: 7 × 1.357.000 + 2 × 112.000 = 9.723.000.
- Sofa Premium, Kimmy, set `2,2,1` + set `2,1,1`, tanpa tunggal tambahan: 9 × 1.357.000 = 12.213.000 (tanpa ekstra).
- Sofa Princess, bahan Kimmy/Clio dan Legacy tersedia; Hummer ("-") tidak bisa dipilih.
- Dipan Queen Crown, Kimmy, lebar 160 = 7.150.000; lebar 195 memakai harga ukuran 200 = 8.935.000; lebar 210 = 8.935.000 × 210 / 200 = 9.381.750.
- Dipan dengan 2 laci: +1.904.000. Laci kulit dengan kain selain Austin/Hummer ditolak.
- DP 50% tidak muncul di laporan laba-rugi; pembatalan karena pelanggan: refund 80%, 20% masuk Pendapatan Lain-lain.
- Pengguna tanpa peran berwenang tidak melihat harga modal; ikon Custom tampil di sidebar.

## 7. Dibiarkan kepada pembangun

Nama persis item dan Price List, tata letak visual, bahasa pesan kesalahan, jenis akun DP, dan rincian impor warna.

## 8. Belum terjawab (pembangun tidak boleh menebak)

1. Daftar warna Kimmy dan Legacy (tidak ada di Whimsical). Sampai ada, keduanya tanpa varian; warna dicatat sebagai teks di pesanan.
2. Kain lain di Whimsical (Oxy, Flow, Bella, Mulan, Milena, Hope, Galaxy, Jeniver, Cempaka, Le Grande, dll.) tidak dibuat di versi ini karena tidak ada di daftar harga.
3. Kaki dan isi catatan 1, 4, 5 di foto yang terpotong: tahap berikutnya.
4. Stok barang jadi custom (item non-stock di versi ini) dan hubungan ke Work Order ditunda ke tahap produksi.
5. Verifikasi seluruh angka harga dari foto (ada yang tidak terbaca, mis. Dipan Throne Upgrade 120, bongkar pasang 160) sebelum diimpor.
