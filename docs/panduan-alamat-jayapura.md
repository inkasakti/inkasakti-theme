# Panduan alamat pengiriman Jayapura

Kasir memilih **Dikirim**, memilih alamat pelanggan atau mencari lokasi baru, lalu mengonfirmasi tujuan dan patokan. Setelah pesanan masuk perjalanan, kurir membuka tujuan dari kartu pengantaran di ponsel.

## 1. Siapkan akun dan wilayah layanan

1. Masuk ke [Google Cloud Console](https://console.cloud.google.com/) dengan akun perusahaan yang berwenang mengelola proyek dan billing.
2. Klik pemilih proyek di bagian atas, pilih **New Project**, lalu beri nama, misalnya **Inkasa Lokasi**. Pilih proyek tersebut sebelum melanjutkan.
3. Buka **Billing** dan tautkan proyek ke akun penagihan perusahaan. Jika belum ada, buat akun penagihan dan lengkapi metode pembayaran.
4. Setelah aplikasi diperbarui dan site dimigrasikan, buka **Inkasakti Theme → Inkasakti Delivery Settings → Wilayah pengiriman** dengan peran System Manager. Periksa dua wilayah pencarian bawaan, **Kota Jayapura** dan **Kabupaten Jayapura**. Patokan gratis ongkir arah Sentani adalah **sampai Kali Bambar**, termasuk tujuan di batas tersebut. Ongkir sesudah batas dan aturan arah lain menunggu keputusan toko. Selama pemeriksaan masih manual, konfirmasikan tujuan yang meragukan ke petugas pengiriman.

## 2. Aktifkan pencarian Google

1. Buka **APIs & Services → Library**, cari **Places API (New)**, lalu klik **Enable**. Rancangan ini menjalankan pencarian melalui server ERP. Tombol navigasi kurir menggunakan Maps URLs.
2. Buka **APIs & Services → Credentials → Create credentials → API key**. Beri nama kunci sesuai lingkungan, misalnya **inkasa-places-staging**.
3. Edit kunci. Di **API restrictions**, pilih **Restrict key**, centang **Places API (New)**, lalu simpan.
4. Di **Application restrictions**, pilih **IP addresses** dan isi IP publik keluar server ERP. Minta admin hosting memastikan IP keluar yang stabil, termasuk bila server menggunakan NAT. IP ponsel kasir tidak diperlukan.
5. Admin menyimpan kunci di pengelola rahasia atau konfigurasi privat site Frappe. Nama konfigurasi yang diusulkan untuk agen adalah `inkasa_google_places_api_key`. Kunci hanya dibaca backend. Saat menyerahkan brief, cukup beri tahu agen nama konfigurasinya.

## 3. Atur biaya sebelum uji

1. Di **Billing → Budgets & alerts**, buat anggaran dengan cakupan proyek ini. Pilih nilai bulanan yang disetujui dan penerima email. Peringatan anggaran hanya memberi pemberitahuan. Tagihan tetap bisa berjalan.
2. Di **APIs & Services → Places API (New) → Quotas & System Limits**, periksa kuota Autocomplete dan Place Details. Sesuaikan batas yang dapat diedit dengan kebutuhan kasir pada jam sibuk. Batas per menit mengatur laju pemakaian.
3. Cek tarif per layanan pada [daftar harga Google](https://developers.google.com/maps/billing-and-pricing/pricing) dan [aturan sesi autocomplete](https://developers.google.com/maps/documentation/places/web-service/session-pricing). Satu pencarian kasir bisa menghasilkan beberapa permintaan. Pemilihan tujuan, field detail, dan penyelesaian sesi memengaruhi biaya. Membuka tautan navigasi kurir bebas biaya Google Maps Platform. [Dokumentasi Maps URLs](https://developers.google.com/maps/documentation/urls/guide)

## 4. Brief siap diberikan ke agen

> Implementasikan pencarian alamat Jayapura untuk pesanan **Dikirim** di ERP Inkasa, dari kasir sampai tombol **Buka Google Maps** pada kartu tujuan kurir. Gunakan kontrak konfigurasi, perilaku, dan uji penerimaan dalam panduan ini. Kerjakan di repo `inkasakti-theme`, verifikasi di staging, dan laporkan hasil uji serta konfigurasi yang dibutuhkan admin.

Ambil wilayah dari `wilayah_pencarian_alamat` dan patokan dari `batas_gratis_ongkir_sentani` di Inkasakti Delivery Settings. Nama kabupaten/kota mengatur cakupan saran. Tampilkan patokan saat kasir memeriksa tujuan arah Sentani. Nama wilayah, kemiripan teks alamat, atau jarak lurus ke Kali Bambar saja tidak cukup untuk memutuskan tarif otomatis.

- **Kasir.** Periksa jalur POS terminal di `terminal/posapp/src`, termasuk formulir pelanggan baru dan penambahan alamat pelanggan lama. Periksa juga POS Frappe di `inkasakti_theme/public/js/pos_delivery.js`. Pertahankan pilihan alamat tersimpan. Tampilkan pencarian Google saat kasir menambah tujuan. Pertahankan input manual dan patokan jika lokasi sulit ditemukan, layanan gagal, atau kunci belum tersedia.
- **Pencarian.** Panggil Autocomplete (New) melalui backend Frappe dengan autentikasi, izin kasir, pembatasan laju, dan bahasa Indonesia. Batasi pencarian ke area Jayapura yang disepakati menggunakan `locationRestriction`. Batas persegi Google hanya menyaring saran secara geografis. Kasir tetap mengonfirmasi wilayah pengiriman. Tunda permintaan saat kasir masih mengetik, abaikan respons usang, dan gunakan token unik per sesi. Saat hasil dipilih, gunakan token yang sama untuk Place Details (New) dengan field Essentials yang diperlukan. Tampilkan atribusi Google sesuai [kebijakan Places](https://developers.google.com/maps/documentation/places/web-service/policies).
- **Data tujuan.** Gunakan `Address` yang terhubung ke `Customer` dan `shipping_address_name` pada invoice. Pertahankan validasi kepemilikan di `inkasakti_theme/pos_delivery.py`. Simpan alamat serta patokan yang diberikan pelanggan. Untuk referensi Google yang disimpan jangka panjang, gunakan Place ID dan ikuti kebijakan penyimpanan Google untuk konten lain. Izinkan koordinat yang diberikan pelanggan sebagai tujuan presisi. Validasi rentangnya.
- **Pengiriman.** Telusuri pemilihan nota/alamat di `inkasakti_theme/delivery/api.py` hingga `delivery_app/src/components/StopCard.jsx`. Bawa tujuan yang benar-benar dipilih ke pemberhentian kurir, termasuk bila dispatcher mengganti alamat. Pesanan yang sudah dijadwalkan harus tetap mengarah ke tujuan yang dikonfirmasi meski alamat utama pelanggan berubah.
- **Navigasi.** Buat tautan HTTPS ke `https://www.google.com/maps/dir/` dengan parameter `api=1` dan `destination`. Gunakan koordinat pelanggan bila dipilih, atau teks tujuan dengan `destination_place_id` bila memakai hasil Google. Pesanan lama bisa memakai teks alamat lengkap. Susun parameter dengan URL encoder. Biarkan Maps memakai posisi kurir sebagai asal. Tampilkan patokan pada kartu kurir. Jika alamat kosong, tampilkan statusnya dan sembunyikan tombol.

## 5. Uji bersama kasir dan kurir

| Coba di staging | Hasil yang harus terlihat |
|---|---|
| Kasir memilih **Dikirim** dan mengetik sebagian nama jalan yang dikenal | Saran relevan muncul di area layanan. Kasir dapat memilih hasil dan mengisi patokan. |
| Pelanggan punya dua alamat, kasir memilih alamat kedua | Tujuan pada nota dan kartu kurir sesuai alamat kedua. Di ponsel, tombol Maps membuka rute ke tujuan itu. |
| Kasir memasukkan titik kiriman pelanggan untuk gang kecil | Maps menunjuk ke koordinat tersebut. Patokan tetap terbaca di kartu kurir. |
| Kasir memilih alamat tersimpan atau memilih **Diambil** | Alamat tersimpan dapat dipakai ulang. Pesanan ambil sendiri dapat diselesaikan tanpa pencarian Google. |
| Kuota habis, kunci salah, atau Google tidak merespons | Kasir dapat melanjutkan dengan alamat manual. Kunci dan detail rahasia tidak muncul di browser atau log. |
| Kurir membuka pesanan lama yang hanya menyimpan teks alamat | Tautan memakai teks alamat yang tersedia. Kurir bisa memeriksa tujuan di Maps. |

## 6. Aktifkan di toko

1. Setelah uji staging lulus, admin menyiapkan kunci produksi yang dibatasi ke IP keluar produksi, lalu mengisi konfigurasi privat pada site produksi.
2. Agen menyerahkan versi aplikasi, langkah migrasi dan build sesuai perubahan aktual, hasil uji, serta cara menonaktifkan pencarian Google. Admin merilis melalui prosedur deployment ERP yang biasa digunakan.
3. Kasir dan kurir mencoba satu pengiriman nyata. Cocokkan tujuan di pesanan, kartu kurir, dan Google Maps. Admin memeriksa pemakaian Places serta laporan billing setelah data tersedia.
4. Jika pencarian bermasalah, nonaktifkan integrasi melalui konfigurasi yang disediakan agen. Gunakan alamat tersimpan atau input manual selama perbaikan.
