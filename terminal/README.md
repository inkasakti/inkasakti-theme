# POS Inkasakti v3

Terminal kasir PT. Inkasakti menggunakan katalog, harga, stok, pelanggan, poin loyalitas, faktur dan shift ERPNext. Sumber frontend berada di `posapp/src` dan backend Frappe di `easy_pos`. Nama app Frappe `easy_pos` dipertahankan untuk kompatibilitas dengan site yang sudah menggunakan v2.2. Terminal memakai token dan font di aplikasi induk `inkasakti_theme`.

Dari direktori bench di server Linux, jalankan:

```bash
git -C apps/inkasakti_theme pull --ff-only origin main
python3 apps/inkasakti_theme/integrations/easypos/install.py erp.inkasakti.co.id
bench restart
```

Pemasang menghubungkan `apps/easy_pos` ke folder `terminal` pada checkout tema. Pada migrasi pertama, checkout EasyPOS lama beserta perubahan lokal disimpan di `archived/inkasakti-pos/`. Perubahan lokal pada checkout lama dapat ditinjau dari salinan itu. Semua site yang memakai app pada bench ini berbagi kode terminal. Aplikasi Frappe Payments dan paket build Yarn tetap diperlukan.

Buka `/posapp` dan pilih profil kasir. Ambil Sendiri mewajibkan nama pengambil dan nomor HP. Dikirim juga mewajibkan alamat. Gunakan menu terminal untuk penjualan, diskon, loyalitas, pelanggan, riwayat faktur, retur, shift, laporan, pengaturan, tampilan pelanggan dan sinkronisasi. Pengaturan PWA dan mode gelap tersedia di frontend.

## Asal sumber dan lisensi

Diadaptasi dari [EasyPOS](https://github.com/aashishvashisht6/EasyPOS/tree/a637bfca32a108a0ff24445bfdc9de81ed6c9c6f), revisi a637bfca32a108a0ff24445bfdc9de81ed6c9c6f, dengan perubahan Inkasakti. Lisensi MIT dan atribusi sumber tercantum di [LICENSE](LICENSE).
