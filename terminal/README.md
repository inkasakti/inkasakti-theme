# POS Inkasakti v3

Terminal kasir PT. Inkasakti menggunakan katalog, harga, stok, pelanggan, poin loyalitas, faktur dan shift ERPNext. Sumber frontend berada di `posapp/src` dan backend Frappe di `easy_pos`. Nama app Frappe `easy_pos` dipertahankan untuk kompatibilitas dengan site yang sudah menggunakan v2.2. Terminal memakai token dan font di aplikasi induk `inkasakti_theme`.

Dari direktori bench di server Linux, jalankan:

```bash
git -C apps/inkasakti_theme pull --ff-only origin main
python3 apps/inkasakti_theme/integrations/easypos/install.py site1.local
bench restart
```

Pemasang menghubungkan `apps/easy_pos` ke folder `terminal` pada checkout tema. Pada migrasi pertama, checkout EasyPOS lama beserta perubahan lokal disimpan di `archived/inkasakti-pos/`. Perubahan lokal pada checkout lama dapat ditinjau dari salinan itu. Semua site yang memakai app pada bench ini berbagi kode terminal. Paket build Yarn (Node.js) diperlukan di server.

Buka `/posapp` dan pilih profil kasir. Setiap pesanan wajib memakai pelanggan bernama (bukan pelanggan default profil) yang punya nomor HP. Nama dan nomor HP diambil dari data Customer. Pesanan Dikirim juga wajib memakai salah satu Address milik pelanggan itu. Gunakan menu terminal untuk penjualan, diskon, loyalitas, pelanggan, riwayat faktur, retur, shift, laporan, pengaturan, tampilan pelanggan dan sinkronisasi. Pengaturan PWA dan mode gelap tersedia di frontend.

Biaya per metode bayar (misalnya QRIS 1%) dan wajib foto bukti transfer diatur di **Inkasakti POS Settings** milik `inkasakti_theme`; lihat README tema, bagian POS kasir.

Pembayaran online (payment gateway Razorpay dari EasyPOS) sengaja dibuang karena tidak dipakai, begitu juga ketergantungan ke app Frappe Payments. Kasir tetap mencatat pembayaran per cara bayar (tunai, transfer, QRIS, kartu) sesuai daftar Mode of Payment di POS Profile, termasuk pembayaran terpisah di beberapa cara bayar.

## Asal sumber dan lisensi

Diadaptasi dari [EasyPOS](https://github.com/aashishvashisht6/EasyPOS/tree/a637bfca32a108a0ff24445bfdc9de81ed6c9c6f), revisi a637bfca32a108a0ff24445bfdc9de81ed6c9c6f, dengan perubahan Inkasakti. Lisensi MIT dan atribusi sumber tercantum di [LICENSE](LICENSE).
