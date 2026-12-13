# Pemeriksaan situs statis

## Hard Gate

- R-02 PASS. Salinan halaman diperiksa untuk tanda pisah panjang.
- R-03 PASS. Chromium pada 320, 390, 704, 928, dan 1440 px tanpa overflow. Target tautan utama minimal 44 px.
- R-17 PASS. Tahun 1984 berasal dari brief.
- R-18 PASS. Halaman berisi materi perusahaan dan produk yang bersumber dari brief.
- R-23 PASS. Logo dari repositori, navigasi disepakati, foto UI8 berlabel ilustrasi, diagram berlabel ilustrasi.
- R-24 PASS. Produk, Produksi, dan Tentang Inkasakti menuju section yang sesuai.
- R-25 PASS. Axe WCAG 2.0/2.1 A dan AA memeriksa kelima viewport tanpa temuan.
- R-26 PASS. Enam tautan lokal berfungsi dan dua tautan eksternal mengarah ke profil terkonfirmasi.
- R-27 N/A. Konten HTML tersedia saat halaman dibuka. Gambar mempunyai teks alternatif dan dimensi.
- R-28 N/A. Halaman tanpa FAQ.
- R-32 PASS. Urutan dimulai dari tautan lewati navigasi. Enter memindahkan fokus ke konten dan mengaktifkan tautan lokal.
- R-33 PASS. Interaksi dan tampilan ditulis langsung pada HTML dan CSS.
- R-34 N/A. Satu tema merek dengan dasar terang.
- R-35 PASS. Delapan tautan diuji di kelima viewport. Hasil ada pada daftar navigasi di bawah. Gambar dan Archivo termuat serta konsol bersih.
- R-36 PASS. Produksi sendiri, lokasi, dan tahun mengikuti brief.
- R-37 PASS. Panduan merek repositori dan konfirmasi pengguna menetapkan arah sebelum build.
- R-38 PASS. Ilustrasi diberi label. Akun Instagram terkonfirmasi dari metadata halaman publik.
- R-39 PASS. Tautan asli, indikator fokus, interaksi pointer, teks alternatif, landmark, bahasa Indonesia, dan dukungan reduced motion.
- R-40 PASS. Dimensi gambar dicantumkan. Gambar pembuka diprioritaskan, gambar kamar dimuat saat mendekati viewport, dan font dihosting lokal. Core Web Vitals belum diukur.

## Purpose Gate

- R-01 PASS. Kuning merek menandai aksi produk dan lapisan atas diagram.
- R-04 PASS. Label teks menyatakan tujuan setiap kontrol.
- R-06 PASS. Archivo lebar mengikuti bentuk huruf dalam logo.
- R-07 PASS. Bidang terang memisahkan teks dari warna furnitur. Bidang gelap membedakan cerita produksi.
- R-08 PASS. Label tautan menyatakan tindakan secara langsung.
- R-09 PASS. Keterangan foto memakai teks polos di bawah gambar.
- R-10 PASS. Bidang menggunakan warna solid.
- R-12 PASS. Pemisah memakai perubahan bidang atau garis.
- R-13 PASS. Fokus memakai garis luar.
- R-14 PASS. Empat kategori ditempatkan dalam daftar, dengan foto kamar sebagai konteks.
- R-19 PASS. Transisi tombol memberi umpan balik hover dan berhenti pada reduced motion.
- R-22 PASS. Diagram berlapis mengilustrasikan busa, bahan yang dijelaskan pada bagian produksi.

## Liveliness

- PASS. ENERGY 2 / RHYTHM 3 / MOTION 1 tercatat dalam arah desain.
- PASS. Susunan bervariasi antara pembuka, daftar produk, produksi, dan sejarah.
- PASS. Judul besar, foto, diagram, dan tahun memimpin bagian masing-masing.
- PASS. Ruang antarbab memisahkan bagian dan memberi tempat untuk judul.
- PASS. Kuning dipakai pada aksi dan diagram.
- PASS. Garis jahitan serta pemisah daftar menghubungkan bahan dengan produk.
- PASS. Design Read diumumkan sebelum implementasi.

## Craftsmanship dan Quality Locks

- C-1 PASS. Pilihan visual tercatat di DESIGN.md.
- C-2 PASS. Semua tautan memiliki tujuan.
- C-3 PASS. Setiap bagian menjawab pertanyaan pengunjung tentang produk, produksi, atau perusahaan.
- C-4 PASS. Chromium diuji pada lima ukuran, dengan keyboard dan reduced motion.
- C-5 PASS. Fakta perusahaan berasal dari brief. Foto berlabel ilustrasi.
- R-05 PASS. Komposisi produk, produksi, dan sejarah berbeda sesuai isi.
- R-11 PASS. Sudut kontrol memakai radius merek 8 px. Foto berbentuk persegi panjang.
- R-15 PASS. Aksi utama berbunyi “Lihat produk” dan menuju bagian produk.
- R-16 PASS. Teks menyebut jenis barang, bahan, dan lokasi produksi.
- R-20 PASS. Logo, Archivo, aksen kuning, dan diagram busa membentuk identitas.
- R-21 PASS. Dasar terang menjaga konteks foto seperti katalog. Bidang gelap khusus untuk produksi.
- R-29 PASS. Netral dengan satu aksen merek pada komponen halaman.
- R-30 PASS. Halaman mengikuti panduan Inkasakti dan cerita produksi Jayapura.
- R-31 PASS. Alasan keputusan utama ada di DESIGN.md.

## Navigasi yang diuji

- Langsung ke konten → fokus ke konten utama.
- Logo Inkasakti → kembali ke atas.
- Produk → bagian Produk.
- Produksi → bagian Produksi.
- Tentang Inkasakti → bagian sejarah.
- Lihat produk → bagian Produk.
- Instagram Inkasa Furniture → URL publik @inkasakti.
- Lihat Ready Stock INKASA → URL publik @readystockinkasa.

Tujuan Instagram diperiksa lewat navigasi terisolasi pada browser uji dan respons HTTP publik secara terpisah.

## Instatic v0.0.24

PASS. ZIP diimpor ke instalasi lokal dengan mode **Keep as stylesheet**. Setelah bahasa situs diatur ke `id`, halaman diterbitkan pada instalasi uji. Chromium memeriksa halaman terbit di 390 dan 1440 px. Archivo dan gambar termuat, navigasi lulus, dan axe tidak melaporkan pelanggaran pada aturan yang diuji.
